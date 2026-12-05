from fastapi import FastAPI

from .guardrails import check_claims
from .models import CheckRequest, CheckResponse


app = FastAPI(
    title="Idea Validator Critic",
    version="0.1.0",
    description="M12 evidence checking and instruction-injection guardrails.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "critic"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/check", response_model=CheckResponse)
def check(request: CheckRequest) -> CheckResponse:
    return check_claims(request)
