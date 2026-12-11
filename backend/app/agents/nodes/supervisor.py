from typing import Literal
from app.agents.state import SupportAgentState
from app.core.logging import logger

def supervisor_post_classification_route(state: SupportAgentState) -> Literal["retrieval", "escalation", "end_clarification"]:
    """
    Supervisor routing decision after Classification:
    - If clarifying question needed -> stop and ask customer.
    - If prompt injection or severe angry threat -> escalate immediately.
    - Otherwise -> proceed to knowledge retrieval.
    """
    if state.get("needs_clarification"):
        logger.info("Supervisor: Clarification needed. Ending turn to prompt user.")
        return "end_clarification"

    if state.get("intent") == "prompt_injection_blocked" or state.get("needs_human"):
        logger.info("Supervisor: Security block or human escalation requested. Routing to escalation.")
        return "escalation"

    if state.get("sentiment") == "angry" and state.get("priority") == "Urgent":
        logger.info("Supervisor: Urgent & angry customer. Routing to immediate escalation.")
        state["escalation_reason"] = "Urgent customer requesting high-priority escalation."
        return "escalation"

    return "retrieval"

def supervisor_post_resolution_route(state: SupportAgentState) -> Literal["escalation", "end_resolved"]:
    """
    Supervisor routing decision after Resolution:
    - If step count exceeded -> escalate (safety cap = 6).
    - If sensitive action requires human approval -> escalate to human queue.
    - If confidence < 0.7 or ungrounded -> escalate to human.
    - If confidence >= 0.7 and grounded -> mark resolved pending customer confirmation.
    """
    step_count = state.get("step_count", 0)
    if step_count >= 6:
        logger.warning(f"Supervisor: Max execution steps reached ({step_count}). Escalating.")
        state["escalation_reason"] = "Maximum automated workflow transitions reached."
        return "escalation"

    if state.get("needs_approval"):
        logger.info("Supervisor: Resolution involves sensitive action requiring human approval. Escalating.")
        state["escalation_reason"] = "Sensitive action (e.g. refund/cancellation) requires human approval."
        return "escalation"

    confidence = state.get("confidence", 0.0)
    grounded = state.get("grounded", False)

    if confidence < 0.7 or not grounded:
        logger.info(f"Supervisor: Low confidence ({confidence}) or ungrounded. Escalating.")
        state["escalation_reason"] = f"Confidence score ({confidence:.2f}) below autonomous threshold (0.70)."
        return "escalation"

    logger.info(f"Supervisor: Confident resolution ({confidence:.2f}). Safe to provide answer.")
    return "end_resolved"
