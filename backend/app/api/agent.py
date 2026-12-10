from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import User, Ticket
from app.schemas import AgentLogOut, ChatResponse
from app.api.deps import get_current_user, get_current_staff
from app.services.ticket_service import TicketService
from app.agents.graph import run_support_workflow

router = APIRouter(tags=["Agent Activity & Execution"])

@router.post("/agent/run/{ticket_id}", response_model=ChatResponse)
def rerun_agent_workflow(
    ticket_id: str,
    current_user: User = Depends(get_current_staff),
    db: Session = Depends(get_db)
):
    """Staff manually triggers re-running the agent workflow for a ticket."""
    ticket = TicketService.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    # Get the latest customer message
    latest_msg = None
    for msg in reversed(ticket.messages):
        if msg.sender_type == "customer":
            latest_msg = msg.content
            break
    
    if not latest_msg:
        latest_msg = ticket.subject

    result = run_support_workflow(
        customer_id=ticket.customer_id,
        message=latest_msg,
        ticket_id=ticket.id
    )

    return ChatResponse(
        reply=result["reply"],
        ticket_id=result["ticket_id"],
        status=result["status"],
        category=result["category"],
        priority=result["priority"],
        sentiment=result.get("sentiment"),
        intent=result.get("intent"),
        confidence=result["confidence"],
        sources=result["sources"],
        needs_human=result["needs_human"],
        needs_clarification=result["needs_clarification"],
        escalation_reason=result.get("escalation_reason")
    )

@router.get("/tickets/{id}/agent-logs", response_model=List[AgentLogOut])
def get_ticket_agent_logs(
    id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve node-by-node execution logs and latency traces for a ticket."""
    ticket = TicketService.get_ticket(db, id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role == "customer" and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    return [AgentLogOut.model_validate(log) for log in ticket.agent_logs]

@router.post("/tickets/{id}/escalate")
def escalate_ticket(
    id: str,
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Customer or agent explicitly requests escalation to human handling."""
    ticket = TicketService.get_ticket(db, id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role == "customer" and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    reason = payload.get("reason", "Customer requested human specialist.")
    ticket.status = "escalated"
    db.commit()

    TicketService.add_message(
        db=db,
        ticket_id=ticket.id,
        sender_type="ai",
        content=f"This ticket has been escalated for human handling. Reason: {reason}. A support agent will connect with you soon."
    )

    return {"message": "Ticket escalated successfully", "ticket_id": ticket.id, "status": ticket.status}

@router.post("/tickets/{id}/assign")
def assign_ticket(
    id: str,
    payload: dict,
    current_user: User = Depends(get_current_staff),
    db: Session = Depends(get_db)
):
    """Staff explicitly assigns ticket to a team member."""
    ticket = TicketService.get_ticket(db, id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    assigned_to = payload.get("assigned_to")
    reason = payload.get("reason", "Manual assignment by supervisor.")
    if not assigned_to:
        raise HTTPException(status_code=400, detail="assigned_to user ID required")

    assignment = TicketService.assign_ticket(
        db=db,
        ticket_id=ticket.id,
        assigned_to=assigned_to,
        assigned_by=current_user.id,
        reason=reason
    )
    return {"message": "Ticket assigned successfully", "assignment_id": assignment.id}
