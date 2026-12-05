"""Package blank, pre-named source and independent reviewer forms."""

from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TEMPLATES = DOCS / "human-review-templates"
OUT = ROOT / "outputs" / "human-review-next"


def reviewer_file(template_name: str, reviewer: str, case_ids: list[str]) -> str:
    source = (TEMPLATES / template_name).read_text(encoding="utf-8")
    header, block = source.split("## Case ", 1)
    header = header.replace("[M Abdullah or M Umar]", reviewer)
    marker = "[case_id]" if template_name.startswith("scorer") else "[holdout_01]"
    return header + "".join(
        "## Case " + block.replace(marker, case_id) + "\n"
        for case_id in case_ids
    )


def main() -> None:
    scorer_ids = [f"scorer_{n:02d}" for n in range(1, 7)]
    holdout_ids = [f"holdout_{n:02d}" for n in range(1, 13)]
    files: dict[str, str] = {
        "README.md": (DOCS / "human-review-next.md").read_text(encoding="utf-8"),
        "track-A/consensus.md": (TEMPLATES / "consensus-form.md").read_text(encoding="utf-8").replace(
            "[A scorer data | B verdict holdout]", "A scorer data"
        ),
        "track-B/consensus.md": (TEMPLATES / "consensus-form.md").read_text(encoding="utf-8").replace(
            "[A scorer data | B verdict holdout]", "B verdict holdout"
        ),
    }
    form = (TEMPLATES / "idea-source-form.md").read_text(encoding="utf-8")
    for case_id in scorer_ids + holdout_ids:
        track = "A scorer data" if case_id.startswith("scorer") else "B verdict holdout"
        folder = "track-A" if case_id.startswith("scorer") else "track-B"
        draft = DOCS / "human-review-source-drafts" / f"{case_id}.md"
        files[f"{folder}/sources/{case_id}.md"] = (
            draft.read_text(encoding="utf-8") if draft.exists()
            else form.replace("[unique_id]", case_id).replace(
                "[A scorer data | B verdict holdout]", track
            )
        )
    for reviewer, slug in (("M Abdullah", "m-abdullah"), ("M Umar", "m-umar")):
        files[f"track-A/{slug}-scores.md"] = reviewer_file(
            "scorer-review-form.md", reviewer, scorer_ids
        )
        files[f"track-B/{slug}-verdicts.md"] = reviewer_file(
            "verdict-review-form.md", reviewer, holdout_ids
        )
    for rubric in sorted((ROOT / "rubrics").glob("*.v1.yaml")):
        files[f"rubrics/{rubric.name}"] = rubric.read_text(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    for relative, contents in files.items():
        path = OUT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
    archive = OUT / "human-review-next-packet.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as package:
        for relative in sorted(files):
            package.write(OUT / relative, relative)
    print(f"Created {len(files)} packet files: {archive}")


if __name__ == "__main__":
    main()
