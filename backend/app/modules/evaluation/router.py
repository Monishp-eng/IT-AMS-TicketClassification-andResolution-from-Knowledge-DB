"""Evaluation route — mounted at /api/evaluate (plan Section 7). Role: admin."""
from fastapi import APIRouter, Depends

from app.core.security import require_role
from app.modules.evaluation import service
from app.modules.evaluation.schemas import EvaluationReport

router = APIRouter(tags=["evaluation"], dependencies=[Depends(require_role("admin"))])


@router.get("", response_model=EvaluationReport)
def run_evaluation():
    return service.run_evaluation()
