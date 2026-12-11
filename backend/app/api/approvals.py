import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import User, Approval, Ticket, MockOrder
from app.schemas import ApprovalOut, ApprovalDecision, TicketUpdate
from app.api.deps import get_current_staff
from app.services.ticket_service import TicketService
from app.core.logging import logger

router = APIRouter(prefix="/approvals", tags=["Sensitive Approvals"])

@router.get("", response_model=List[ApprovalOut])
def list_approvals(
    status: Optional[str] = None,
    current_user: User = Depends(get_current_staff),
    db: Session = Depends(get_db)
):
    """List pending or reviewed sensitive approvals (Staff only)."""
    query = db.query(Approval)
    if status:
        query = query.filter(Approval.status == status)
    approvals = query.order_by(Approval.created_at.desc()).all()
    
    return [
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
        for a in approvals
    ]

@router.post("/{id}/decision", response_model=ApprovalOut)
def decide_approval(
    id: int,
    decision_in: ApprovalDecision,
    current_user: User = Depends(get_current_staff),
    db: Session = Depends(get_db)
):
    """Approve or reject a sensitive action (e.g. refund, cancellation)."""
    approval = db.query(Approval).filter(Approval.id == id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if approval.status != "pending":
        raise HTTPException(status_code=400, detail=f"Approval has already been {approval.status}")

    decision_clean = decision_in.decision.strip().lower()
    if decision_clean not in ["approve", "reject"]:
        raise HTTPException(status_code=400, detail="Decision must be 'approve' or 'reject'")

    new_status = "approved" if decision_clean == "approve" else "rejected"
    approval.status = new_status
    approval.approved_by = current_user.id
    approval.resolved_at = datetime.datetime.now(datetime.timezone.utc)

    # Apply business action side-effect on approval
    details = approval.details_dict
    order_number = details.get("order_number")
    if new_status == "approved" and approval.action == "order_cancellation" and order_number:
        order = db.query(MockOrder).filter(MockOrder.order_number == str(order_number).lstrip("#")).first()
        if order:
            order.status = "cancelled"

    db.commit()
    db.refresh(approval)

    # Post notification message into ticket conversation
    action_name = approval.action.replace("_", " ").title()
    note_text = f" (Note: {decision_in.note})" if decision_in.note else ""
    msg_content = f"**Staff Decision**: {action_name} request #{approval.id} was **{new_status.upper()}** by {current_user.name}{note_text}."
    
    TicketService.add_message(
        db=db,
        ticket_id=approval.ticket_id,
        sender_type="human",
        sender_id=current_user.id,
        content=msg_content
    )

    # Update ticket status accordingly
    ticket = TicketService.get_ticket(db, approval.ticket_id)
    if ticket:
        if new_status == "approved":
            ticket.status = "resolved"
            ticket.resolved_by = "human"
            ticket.resolved_at = datetime.datetime.now(datetime.timezone.utc)
        else:
            ticket.status = "in_progress_human"
            ticket.resolved_by = None
        db.commit()

    logger.info(f"Approval #{approval.id} {new_status} by {current_user.name}")
    return ApprovalOut(
        id=approval.id,
        ticket_id=approval.ticket_id,
        action=approval.action,
        details=approval.details_dict,
        requested_by=approval.requested_by,
        approved_by=approval.approved_by,
        status=approval.status,
        created_at=approval.created_at,
        resolved_at=approval.resolved_at
    )
