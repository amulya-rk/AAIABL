from app.agents.state import SupportAgentState
from app.agents.nodes.logger_decorator import log_agent_node
from app.db.session import SessionLocal
from app.db.models import Ticket
from app.services.ticket_service import TicketService
from app.schemas import TicketUpdate
from app.core.logging import logger

@log_agent_node("classification")
def classification_node(state: SupportAgentState) -> SupportAgentState:
    """
    Assigns category, urgency, priority with sentiment-based boosting.
    Creates or updates the ticket in PostgreSQL / SQLite database.
    """
    category = state.get("category", "Other")
    priority = state.get("priority", "Medium")
    sentiment = state.get("sentiment", "neutral")
    intent = state.get("intent", "general_inquiry")
    customer_id = state.get("customer_id", "usr-cust-001")
    current_message = state.get("current_message", "")

    # Priority boosting rule: Angry or distressed customers get higher priority
    if sentiment in ["angry", "frustrated"] and priority in ["Low", "Medium"]:
        priority = "High"
    if "lawyer" in current_message.lower() or "sue" in current_message.lower() or "fraud" in current_message.lower():
        priority = "Urgent"

    state["priority"] = priority
    state["category"] = category
    state["step_count"] = state.get("step_count", 0) + 1

    db = SessionLocal()
    try:
        ticket_id = state.get("ticket_id")
        if not ticket_id or ticket_id == "T-TEMP":
            # Generate descriptive subject from query
            subject = current_message[:60].strip()
            if len(current_message) > 60:
                subject += "..."
            
            new_ticket = TicketService.create_ticket(
                db=db,
                customer_id=customer_id,
                subject=subject,
                category=category,
                priority=priority,
                initial_message=current_message,
                intent=intent,
                sentiment=sentiment,
                ai_confidence=0.0
            )
            state["ticket_id"] = new_ticket.id
            state["ticket_status"] = "classified"
        else:
            # Update existing ticket
            TicketService.update_ticket(
                db=db,
                ticket_id=ticket_id,
                update_data=TicketUpdate(
                    category=category,
                    priority=priority,
                    intent=intent,
                    sentiment=sentiment,
                    status="in_progress_ai"
                )
            )
            state["ticket_status"] = "in_progress_ai"
    finally:
        db.close()

    return state
