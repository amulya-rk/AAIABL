from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from app.services.rag_service import rag_service
from app.services.order_service import OrderService
from app.services.ticket_service import TicketService
from app.schemas import TicketUpdate
from app.core.logging import logger

def search_kb_tool(query: str, top_k: int = 4, category: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves relevant policy documents from knowledge base vector index."""
    return rag_service.search(query=query, top_k=top_k, category=category)

def get_order_status_tool(
    order_number: str,
    db: Session,
    customer_email: Optional[str] = None,
    enforce_ownership: bool = False,
) -> Optional[Dict[str, Any]]:
    """Checks real-time status of an order in business database."""
    return OrderService.get_order_status(
        db,
        order_number,
        customer_email=customer_email,
        enforce_ownership=enforce_ownership,
    )

def request_refund_tool(ticket_id: str, order_number: str, amount: float, reason: str, db: Session):
    """Creates a pending approval request for a sensitive refund action."""
    return OrderService.request_refund(db, ticket_id, order_number, amount, reason)

def request_cancellation_tool(ticket_id: str, order_number: str, reason: str, db: Session):
    """Creates a pending approval request for an order cancellation action."""
    return OrderService.request_cancellation(db, ticket_id, order_number, reason)

def create_ticket_tool(
    db: Session,
    customer_id: str,
    subject: str,
    category: str = "Other",
    priority: str = "Medium",
    initial_message: Optional[str] = None,
    intent: Optional[str] = None,
    sentiment: Optional[str] = "neutral",
    ai_confidence: float = 0.0
):
    """Creates a new ticket in the database."""
    return TicketService.create_ticket(
        db=db,
        customer_id=customer_id,
        subject=subject,
        category=category,
        priority=priority,
        initial_message=initial_message,
        intent=intent,
        sentiment=sentiment,
        ai_confidence=ai_confidence
    )

def update_ticket_tool(db: Session, ticket_id: str, **kwargs):
    """Updates ticket fields."""
    update_data = TicketUpdate(**kwargs)
    return TicketService.update_ticket(db, ticket_id, update_data)

def assign_ticket_tool(db: Session, ticket_id: str, assigned_to: str, assigned_by: str = "ai", reason: Optional[str] = None):
    """Assigns ticket to a support specialist."""
    return TicketService.assign_ticket(db, ticket_id, assigned_to, assigned_by, reason)
