from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas import MetricsSummary
from app.api.deps import get_current_staff
from app.services.ticket_service import TicketService

router = APIRouter(prefix="/metrics", tags=["Analytics & Metrics"])

@router.get("/summary", response_model=MetricsSummary)
def get_metrics_summary(
    current_user = Depends(get_current_staff),
    db: Session = Depends(get_db)
):
    """Retrieve operational KPIs: resolution rate, confidence, latency, category breakdown."""
    data = TicketService.get_metrics_summary(db)
    return MetricsSummary(**data)
