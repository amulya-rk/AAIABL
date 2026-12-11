from typing import Dict, Any, Optional
from langgraph.graph import StateGraph, END
from app.agents.state import SupportAgentState
from app.agents.nodes.interaction import interaction_node
from app.agents.nodes.classification import classification_node
from app.agents.nodes.retrieval import retrieval_node
from app.agents.nodes.resolution import resolution_node
from app.agents.nodes.escalation import escalation_node
from app.agents.nodes.supervisor import (
    supervisor_post_classification_route,
    supervisor_post_resolution_route
)
from app.db.session import SessionLocal
from app.services.ticket_service import TicketService
from app.schemas import TicketUpdate
from app.core.logging import logger

def build_support_graph():
    workflow = StateGraph(SupportAgentState)

    # Add agent nodes
    workflow.add_node("interaction", interaction_node)
    workflow.add_node("classification", classification_node)
    workflow.add_node("retrieval", retrieval_node)
    workflow.add_node("resolution", resolution_node)
    workflow.add_node("escalation", escalation_node)

    # Set workflow flow
    workflow.set_entry_point("interaction")
    workflow.add_edge("interaction", "classification")

    # Supervisor conditional routing after classification
    workflow.add_conditional_edges(
        "classification",
        supervisor_post_classification_route,
        {
            "retrieval": "retrieval",
            "escalation": "escalation",
            "end_clarification": END
        }
    )

    # Retrieval goes straight to resolution
    workflow.add_edge("retrieval", "resolution")

    # Supervisor conditional routing after resolution
    workflow.add_conditional_edges(
        "resolution",
        supervisor_post_resolution_route,
        {
            "escalation": "escalation",
            "end_resolved": END
        }
    )

    # Escalation terminates the graph
    workflow.add_edge("escalation", END)

    return workflow.compile()

# Compile the singleton agent graph
support_graph = build_support_graph()

def run_support_workflow(
    customer_id: str,
    message: str,
    ticket_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes the multi-node agentic workflow for a customer message.
    Updates the database with messages, ticket state, and agent logs.
    """
    history_messages = []
    if ticket_id:
        db = SessionLocal()
        try:
            existing_ticket = TicketService.get_ticket(db, ticket_id)
            if existing_ticket and existing_ticket.messages:
                history_messages = [
                    {
                        "sender_type": m.sender_type,
                        "content": m.content,
                    }
                    for m in existing_ticket.messages
                ]
        finally:
            db.close()

    initial_state: SupportAgentState = {
        "customer_id": customer_id,
        "current_message": message,
        "messages": history_messages,
        "ticket_id": ticket_id or "T-TEMP",
        "step_count": 0,
        "confidence": 0.0,
        "grounded": False,
        "needs_human": False,
        "needs_clarification": False,
        "retrieved_chunks": [],
        "sources": []
    }

    logger.info(f"Starting support agent workflow for customer {customer_id}, ticket: {ticket_id}")
    final_state = support_graph.invoke(initial_state)

    final_ticket_id = final_state.get("ticket_id")
    reply = final_state.get("draft_reply")

    if final_state.get("needs_clarification"):
        reply = final_state.get("clarification_prompt", "Could you provide additional details regarding your request?")
        final_state["draft_reply"] = reply

    confidence = final_state.get("confidence", 0.0)
    if final_state.get("needs_clarification"):
        final_status = "awaiting_customer_confirmation"
        resolved_by = None
    elif final_state.get("needs_human") or confidence < 0.7:
        final_status = "escalated"
        resolved_by = None
    else:
        final_status = "awaiting_customer_confirmation"
        resolved_by = "ai"

    db = SessionLocal()
    try:
        # Save AI reply message to conversation
        if reply and final_ticket_id and final_ticket_id != "T-TEMP":
            TicketService.add_message(
                db=db,
                ticket_id=final_ticket_id,
                sender_type="ai",
                content=reply,
                sources=final_state.get("sources", [])
            )

            TicketService.update_ticket(
                db=db,
                ticket_id=final_ticket_id,
                update_data=TicketUpdate(
                    status=final_status,
                    resolved_by=resolved_by
                )
            )

            ticket_rec = TicketService.get_ticket(db, final_ticket_id)
            if ticket_rec:
                ticket_rec.ai_confidence = confidence
                db.commit()

    finally:
        db.close()

    return {
        "reply": reply or "Your request has been received and logged.",
        "ticket_id": final_ticket_id,
        "status": final_status,
        "category": final_state.get("category", "Other"),
        "priority": final_state.get("priority", "Medium"),
        "sentiment": final_state.get("sentiment", "neutral"),
        "intent": final_state.get("intent", "general_inquiry"),
        "confidence": confidence,
        "sources": final_state.get("sources", []),
        "needs_human": final_state.get("needs_human", False),
        "needs_clarification": final_state.get("needs_clarification", False),
        "escalation_reason": final_state.get("escalation_reason")
    }
