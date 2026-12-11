from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import User, Ticket
from app.schemas import AgentLogOut, ChatResponse, TicketEscalateRequest, TicketAssignRequest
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
    payload: Optional[TicketEscalateRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Customer or agent explicitly requests escalation to human handling."""
    ticket = TicketService.get_ticket(db, id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role == "customer" and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    reason = (payload.reason.strip() if payload and payload.reason else "Customer requested human specialist.")
    ticket.status = "escalated"
    ticket.resolved_by = None
    db.commit()

    # Auto-assign to least-loaded support agent if no active assignment exists
    has_active = any(a.status == "active" for a in ticket.assignments)
    assigned_name = None
    if not has_active:
        assignee = TicketService.select_least_loaded_staff(db, preferred_role="agent")
        if assignee:
            TicketService.assign_ticket(
                db=db,
                ticket_id=ticket.id,
                assigned_to=assignee.id,
                assigned_by="ai" if current_user.role == "customer" else current_user.id,
                reason=reason,
            )
            # Keep status as escalated when manually escalated until human replies
            ticket.status = "escalated"
            db.commit()
            assigned_name = assignee.name

    TicketService.log_agent_action(
        db=db,
        ticket_id=ticket.id,
        agent_name="escalation",
        input_summary=f"Manual escalation requested by {current_user.role}",
        output_summary=f"Escalated to {assigned_name or 'support queue'}. Reason: {reason}",
        decision=f"Manual escalation: {reason}",
        tool_called="assign_ticket",
        latency_ms=1.0,
        tokens_used=0,
    )

    TicketService.add_message(
        db=db,
        ticket_id=ticket.id,
        sender_type="ai",
        content=f"This ticket has been escalated for human handling. Reason: {reason}. A support agent will connect with you soon."
    )

    return {
        "message": "Ticket escalated successfully",
        "ticket_id": ticket.id,
        "status": ticket.status,
        "assigned_to": assigned_name,
    }

@router.post("/tickets/{id}/assign")
def assign_ticket(
    id: str,
    payload: TicketAssignRequest,
    current_user: User = Depends(get_current_staff),
    db: Session = Depends(get_db)
):
    """Staff explicitly assigns ticket to a team member."""
    ticket = TicketService.get_ticket(db, id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    assignee = db.query(User).filter(User.id == payload.assigned_to, User.role.in_(["agent", "admin"])).first()
    if not assignee:
        raise HTTPException(status_code=404, detail="Target staff user not found")

    assignment = TicketService.assign_ticket(
        db=db,
        ticket_id=ticket.id,
        assigned_to=assignee.id,
        assigned_by=current_user.id,
        reason=payload.reason or "Manual assignment by supervisor."
    )
    return {
        "message": "Ticket assigned successfully",
        "assignment_id": assignment.id,
        "assignee_name": assignee.name,
    }
