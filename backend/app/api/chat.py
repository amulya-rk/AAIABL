from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import User, Ticket
from app.schemas import ChatMessageCreate, ChatResponse, MessageOut
from app.api.deps import get_current_user
from app.services.ticket_service import TicketService
from app.agents.graph import run_support_workflow

router = APIRouter(prefix="/chat", tags=["Chat & Customer Support"])

@router.post("/message", response_model=ChatResponse)
def send_chat_message(
    chat_in: ChatMessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Customer sends a support message.
    - If no ticket_id is provided, checks for an existing open ticket or creates one.
    - Saves the customer message.
    - Executes the multi-node LangGraph agent workflow.
    - Returns AI grounded reply, ticket ID, status, priority, and citations.
    """
    ticket_id = chat_in.ticket_id

    # If ticket_id provided, verify customer ownership
    if ticket_id:
        ticket = TicketService.get_ticket(db, ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")
        if current_user.role == "customer" and ticket.customer_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied to this ticket")
        
        # Save customer message to ticket conversation
        TicketService.add_message(
            db=db,
            ticket_id=ticket.id,
            sender_type="customer",
            sender_id=current_user.id,
            content=chat_in.content
        )

    # Run the autonomous agent workflow
    result = run_support_workflow(
        customer_id=current_user.id,
        message=chat_in.content,
        ticket_id=ticket_id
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

@router.get("/{ticket_id}/messages", response_model=List[MessageOut])
def get_ticket_messages(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve full conversation history for a specific ticket."""
    ticket = TicketService.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role == "customer" and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to this ticket")

    messages = []
    for msg in ticket.messages:
        messages.append(
            MessageOut(
                id=msg.id,
                ticket_id=msg.ticket_id,
                sender_type=msg.sender_type,
                sender_id=msg.sender_id,
                sender_name=msg.sender.name if msg.sender else ("AI Assistant" if msg.sender_type == "ai" else "Customer"),
                content=msg.content,
                sources=msg.sources_list,
                created_at=msg.created_at
            )
        )
    return messages
