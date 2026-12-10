from app.agents.state import SupportAgentState
from app.agents.nodes.logger_decorator import log_agent_node
from app.agents.tools import assign_ticket_tool, update_ticket_tool
from app.services.llm_service import llm_service
from app.db.session import SessionLocal
from app.db.models import User
from app.core.logging import logger

@log_agent_node("escalation")
def escalation_node(state: SupportAgentState) -> SupportAgentState:
    """
    Summarizes the case, selects human agent based on workload and role,
    and transitions the ticket status to 'escalated' or 'assigned'.
    """
    ticket_id = state.get("ticket_id")
    query = state.get("current_message", "")
    intent = state.get("intent", "general_inquiry")
    sentiment = state.get("sentiment", "neutral")
    reason = state.get("escalation_reason") or "Requires human review or sensitive approval."

    escalation_data = llm_service.summarize_escalation(
        ticket_id=ticket_id or "T-TEMP",
        subject=state.get("category", "Support Inquiry"),
        query=query,
        intent=intent,
        sentiment=sentiment,
        reason=reason
    )

    state["needs_human"] = True
    state["assignee_role"] = escalation_data.get("assignee_role", "agent")
    
    # If prompt injection blocked, give strict quarantine reply
    if intent == "prompt_injection_blocked":
        state["draft_reply"] = (
            "I cannot process system override instructions. Your request has been quarantined and flagged for supervisor review."
        )
    elif not state.get("draft_reply") or state.get("confidence", 0.0) < 0.7:
        state["draft_reply"] = (
            f"I have reviewed your query. To ensure this is handled thoroughly and accurately, "
            f"I have escalated your ticket to our dedicated support specialist team ({state['assignee_role'].upper()}).\n\n"
            f"**Escalation Summary**: {reason}\n"
            f"An agent will review your request and respond to you directly."
        )

    db = SessionLocal()
    try:
        # Find appropriate staff user
        target_role = state["assignee_role"]
        assignee = db.query(User).filter(User.role == target_role).first()
        if not assignee:
            assignee = db.query(User).filter(User.role.in_(["agent", "admin"])).first()

        assigned_to_id = assignee.id if assignee else "usr-agent-001"

        if ticket_id and ticket_id != "T-TEMP":
            # Assign ticket
            assign_ticket_tool(
                db=db,
                ticket_id=ticket_id,
                assigned_to=assigned_to_id,
                assigned_by="ai",
                reason=reason
            )
            # Update ticket status to escalated
            update_ticket_tool(
                db=db,
                ticket_id=ticket_id,
                status="escalated",
                resolved_by=None
            )
            state["ticket_status"] = "escalated"
    finally:
        db.close()

    state["step_count"] = state.get("step_count", 0) + 1
    return state
