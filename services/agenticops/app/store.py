from __future__ import annotations

import hashlib

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from .database import Base, SessionLocal, engine
from .models import (
    ArtifactCreate, ArtifactMetadata, ArtifactRecord, EvaluationCreate,
    EvaluationRecord, IngestResult, PromptRecord, PromptRegistration,
    RunSummary, TraceBatch, TraceRecord,
)
from .crypto import ArtifactCipher
from .tables import ArtifactRow, EvaluationRow, PromptRow, TraceRow


class AgenticOpsStore:
    def create_schema(self) -> None:
        Base.metadata.create_all(engine)

    def clear(self) -> None:
        with SessionLocal.begin() as session:
            session.execute(delete(TraceRow))
            session.execute(delete(PromptRow))
            session.execute(delete(EvaluationRow))
            session.execute(delete(ArtifactRow))

    def ingest(self, batch: TraceBatch) -> IngestResult:
        inserted = 0
        with SessionLocal() as session:
            for record in batch.records:
                row = TraceRow(**record.model_dump())
                session.add(row)
                try:
                    session.commit()
                    inserted += 1
                except IntegrityError:
                    session.rollback()
        return IngestResult(
            received=len(batch.records), inserted=inserted,
            duplicates=len(batch.records) - inserted,
        )

    def events(self, run_id: str) -> list[TraceRecord]:
        with SessionLocal() as session:
            rows = session.scalars(
                select(TraceRow).where(TraceRow.run_id == run_id).order_by(TraceRow.ts, TraceRow.step_id)
            ).all()
        return [self._trace(row) for row in rows]

    def runs(self, limit: int = 100) -> list[RunSummary]:
        with SessionLocal() as session:
            run_ids = session.scalars(
                select(TraceRow.run_id).group_by(TraceRow.run_id)
                .order_by(func.max(TraceRow.ts).desc()).limit(limit)
            ).all()
        return [self.run_summary(run_id) for run_id in run_ids]

    def run_summary(self, run_id: str) -> RunSummary:
        events = self.events(run_id)
        if not events:
            raise KeyError(run_id)
        return RunSummary(
            run_id=run_id, service=events[0].service,
            started_at=min(item.ts for item in events), finished_at=max(item.ts for item in events),
            steps=len(events), cost_usd=round(sum(item.cost_usd for item in events), 6),
            latency_ms=sum(item.latency_ms for item in events),
            retries=sum(item.retries for item in events),
            cache_hits=sum(item.cache_hit for item in events),
            errors=sum(bool(item.error) or item.kind == "error" for item in events),
            status="failed" if any(item.error or item.kind == "error" for item in events) else "completed",
        )

    def metrics(self) -> dict[str, float | int]:
        with SessionLocal() as session:
            rows = session.scalars(select(TraceRow)).all()
            runs = session.scalar(select(func.count(func.distinct(TraceRow.run_id)))) or 0
        return {
            "runs_total": runs,
            "events_total": len(rows),
            "errors_total": sum(bool(row.error) or row.kind == "error" for row in rows),
            "cost_usd_total": round(sum(row.cost_usd for row in rows), 6),
            "latency_ms_total": sum(row.latency_ms for row in rows),
            "retries_total": sum(row.retries for row in rows),
            "cache_hits_total": sum(row.cache_hit for row in rows),
            "approvals_total": sum(row.kind == "approval" for row in rows),
            "tool_calls_total": sum(row.kind == "tool_call" for row in rows),
            "scorer_fallbacks_total": sum(row.tool == "score_fallback" for row in rows),
        }

    def register_prompt(self, request: PromptRegistration) -> PromptRecord:
        digest = hashlib.sha256(request.template.encode()).hexdigest()
        row = PromptRow(
            **request.model_dump(exclude={"metadata"}), prompt_metadata=request.metadata,
            content_hash=digest, active=False,
        )
        with SessionLocal() as session:
            session.add(row)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise ValueError("prompt name and version already exist") from exc
            session.refresh(row)
        return self._prompt(row)

    def activate_prompt(self, name: str, version: str) -> PromptRecord:
        with SessionLocal.begin() as session:
            row = session.scalar(select(PromptRow).where(PromptRow.name == name, PromptRow.version == version))
            if not row:
                raise KeyError(f"{name}:{version}")
            session.execute(update(PromptRow).where(PromptRow.name == name).values(active=False))
            row.active = True
        return self.get_prompt(name, version)

    def get_prompt(self, name: str, version: str | None = None) -> PromptRecord:
        with SessionLocal() as session:
            query = select(PromptRow).where(PromptRow.name == name)
            query = query.where(PromptRow.version == version) if version else query.where(PromptRow.active.is_(True))
            row = session.scalar(query)
            if not row:
                raise KeyError(name)
        return self._prompt(row)

    def save_evaluation(self, request: EvaluationCreate) -> EvaluationRecord:
        row = EvaluationRow(**request.model_dump())
        with SessionLocal() as session:
            session.add(row)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise ValueError("evaluation_id already exists") from exc
            session.refresh(row)
        return self._evaluation(row)

    def evaluations(self, limit: int = 100) -> list[EvaluationRecord]:
        with SessionLocal() as session:
            rows = session.scalars(select(EvaluationRow).order_by(EvaluationRow.created_at.desc()).limit(limit)).all()
        return [self._evaluation(row) for row in rows]

    def save_artifact(self, request: ArtifactCreate) -> ArtifactMetadata:
        snapshot = request.model_dump(mode="json")
        ciphertext, content_hash = ArtifactCipher().encrypt(snapshot)
        row = ArtifactRow(
            artifact_id=request.artifact_id, run_id=request.run_id,
            workflow=request.workflow, workflow_version=request.workflow_version,
            schema_version=request.schema_version, ciphertext=ciphertext,
            content_hash=content_hash, source_commit=request.source_commit,
        )
        with SessionLocal() as session:
            session.add(row)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise ValueError("artifact_id already exists") from exc
            session.refresh(row)
        return self._artifact_metadata(row)

    def artifact(self, artifact_id: str) -> ArtifactRecord:
        with SessionLocal() as session:
            row = session.get(ArtifactRow, artifact_id)
            if not row:
                raise KeyError(artifact_id)
            snapshot = ArtifactCipher().decrypt(row.ciphertext, row.content_hash)
            metadata = self._artifact_metadata(row)
        return ArtifactRecord(
            **metadata.model_dump(),
            input_payload=snapshot["input_payload"],
            output_payload=snapshot["output_payload"],
            config_versions=snapshot.get("config_versions", {}),
        )

    @staticmethod
    def _trace(row: TraceRow) -> TraceRecord:
        return TraceRecord(**{column.name: getattr(row, column.name) for column in TraceRow.__table__.columns if column.name != "id"})

    @staticmethod
    def _prompt(row: PromptRow) -> PromptRecord:
        return PromptRecord(
            name=row.name, version=row.version, template=row.template,
            variables=row.variables, metadata=row.prompt_metadata,
            content_hash=row.content_hash, active=row.active, created_at=row.created_at,
        )

    @staticmethod
    def _evaluation(row: EvaluationRow) -> EvaluationRecord:
        return EvaluationRecord(
            evaluation_id=row.evaluation_id, model=row.model,
            dataset_version=row.dataset_version, metrics=row.metrics,
            passed=row.passed, notes=row.notes, created_at=row.created_at,
        )

    @staticmethod
    def _artifact_metadata(row: ArtifactRow) -> ArtifactMetadata:
        return ArtifactMetadata(
            artifact_id=row.artifact_id, run_id=row.run_id,
            workflow=row.workflow, workflow_version=row.workflow_version,
            schema_version=row.schema_version, content_hash=row.content_hash,
            source_commit=row.source_commit, created_at=row.created_at,
        )


store = AgenticOpsStore()
