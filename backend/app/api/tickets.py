from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import User, Ticket
from app.schemas import (
    TicketCreate, TicketUpdate, TicketOut, TicketDetailOut,
    MessageOut, AgentLogOut, ApprovalOut, AssignmentOut, TicketReplyCreate
)
from app.api.deps import get_current_user, get_current_staff
from app.services.ticket_service import TicketService

router = APIRouter(prefix="/tickets", tags=["Tickets"])

def format_ticket_out(t: Ticket) -> TicketOut:
    active_assignment = next((a for a in (t.assignments or []) if a.status == "active"), None)
    assigned_name = active_assignment.assignee.name if (active_assignment and active_assignment.assignee) else None
    return TicketOut(
        id=t.id,
        customer_id=t.customer_id,
        customer_name=t.customer.name if t.customer else None,
        customer_email=t.customer.email if t.customer else None,
        subject=t.subject,
        category=t.category,
        priority=t.priority,
        status=t.status,
        intent=t.intent,
        sentiment=t.sentiment,
        ai_confidence=t.ai_confidence or 0.0,
        resolved_by=t.resolved_by,
        created_at=t.created_at,
        updated_at=t.updated_at,
        resolved_at=t.resolved_at,
        message_count=len(t.messages),
        assigned_to_name=assigned_name,
    )

@router.post("", response_model=TicketOut)
def create_ticket(
    ticket_in: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Manually creates a new support ticket."""
    ticket = TicketService.create_ticket(
        db=db,
        customer_id=current_user.id,
        subject=ticket_in.subject,
        category=ticket_in.category or "Other",
        priority=ticket_in.priority or "Medium",
        initial_message=ticket_in.initial_message
    )
    return format_ticket_out(ticket)

@router.get("", response_model=List[TicketOut])
def list_tickets(
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    resolved_by: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List tickets.
    Customers only see their own tickets.
    Staff (agents/admins) see all tickets and can filter by status, priority, category.
    """
    tickets = TicketService.list_tickets(
        db=db,
        current_user=current_user,
        status=status,
        priority=priority,
        category=category,
        resolved_by=resolved_by,
        search=search
    )
    return [format_ticket_out(t) for t in tickets]

@router.get("/{id}", response_model=TicketDetailOut)
def get_ticket_detail(
    id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve full ticket detail including conversation messages, agent activity logs, and approvals."""
    ticket = TicketService.get_ticket(db, id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role == "customer" and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to this ticket")

    messages = [
        MessageOut(
            id=m.id,
            ticket_id=m.ticket_id,
            sender_type=m.sender_type,
            sender_id=m.sender_id,
            sender_name=m.sender.name if m.sender else ("AI Assistant" if m.sender_type == "ai" else "Customer"),
            content=m.content,
            sources=m.sources_list,
            created_at=m.created_at
        )
        for m in ticket.messages
    ]

    logs = [
        AgentLogOut.model_validate(log)
        for log in ticket.agent_logs
    ]

    approvals = [
        ApprovalOut(
            id=a.id,
            ticket_id=a.ticket_id,
            action=a.action,
            details=a.details_dict,
            requested_by=a.requested_by,
            approved_by=a.approved_by,
            status=a.status,
            created_at=a.created_at,
            resolved_at=a.resolved_at
        )
        for a in ticket.approvals
    ]

    assignments = [
        AssignmentOut(
            id=asgn.id,
            ticket_id=asgn.ticket_id,
            assigned_to=asgn.assigned_to,
            assignee_name=asgn.assignee.name if asgn.assignee else None,
            assigned_by=asgn.assigned_by,
            reason=asgn.reason,
            status=asgn.status,
            assigned_at=asgn.assigned_at,
        )
        for asgn in ticket.assignments
    ]

    out = format_ticket_out(ticket)
    return TicketDetailOut(
        **out.model_dump(),
        messages=messages,
        agent_logs=logs,
        approvals=approvals,
        assignments=assignments,
    )

@router.patch("/{id}", response_model=TicketOut)
def update_ticket(
    id: str,
    update_data: TicketUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update ticket attributes. Customers can close their own tickets; staff can update any attribute."""
    ticket = TicketService.get_ticket(db, id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role == "customer":
        if ticket.customer_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
        # Customers are allowed to confirm resolution or close
        if update_data.status not in ["resolved", "closed", None]:
            raise HTTPException(status_code=403, detail="Customers can only close or confirm resolution of their ticket")
    else:
        # If staff marks ticket resolved/closed without specifying resolved_by, attribute human if not AI-resolved
        if update_data.status in ["resolved", "closed"] and not update_data.resolved_by and not ticket.resolved_by:
            update_data.resolved_by = "human"

    updated = TicketService.update_ticket(db, id, update_data)
    return format_ticket_out(updated)

@router.post("/{id}/reply", response_model=MessageOut)
def reply_to_ticket(
    id: str,
    reply_data: TicketReplyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a reply to a ticket (from customer or human staff agent)."""
    ticket = TicketService.get_ticket(db, id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    content = reply_data.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Reply content cannot be empty")

    sender_type = "customer" if current_user.role == "customer" else "human"
    if sender_type == "customer" and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    msg = TicketService.add_message(
        db=db,
        ticket_id=ticket.id,
        sender_type=sender_type,
        sender_id=current_user.id,
        content=content
    )

    # If human agent replied, mark status in_progress_human
    if sender_type == "human" and ticket.status in ["new", "classified", "escalated", "assigned", "in_progress_ai", "awaiting_customer_confirmation"]:
        TicketService.update_ticket(db, ticket.id, TicketUpdate(status="in_progress_human", resolved_by=None))

    return MessageOut(
        id=msg.id,
        ticket_id=msg.ticket_id,
        sender_type=msg.sender_type,
        sender_id=msg.sender_id,
        sender_name=current_user.name,
        content=msg.content,
        sources=[],
        created_at=msg.created_at
    )
