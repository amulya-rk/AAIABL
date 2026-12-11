from app.agents.state import SupportAgentState
from app.agents.nodes.logger_decorator import log_agent_node
from app.services.llm_service import llm_service
from app.core.logging import logger

@log_agent_node("interaction")
def interaction_node(state: SupportAgentState) -> SupportAgentState:
    """
    Analyzes customer query, extracts intent, entities, sentiment,
    and identifies whether clarifying details are required.
    """
    message = state.get("current_message", "")
    history = state.get("messages", [])
    analysis = llm_service.analyze_intent_and_entities(message, history=history)

    state["intent"] = analysis.get("intent", "general_inquiry")
    state["category"] = analysis.get("category", "Other")
    state["priority"] = analysis.get("priority", "Medium")
    state["sentiment"] = analysis.get("sentiment", "neutral")
    state["entities"] = analysis.get("entities", {})
    state["needs_clarification"] = analysis.get("needs_clarification", False)
    state["clarification_prompt"] = analysis.get("clarification_prompt")
    state["step_count"] = state.get("step_count", 0) + 1

    if analysis.get("security_alert"):
        state["needs_human"] = True
        state["escalation_reason"] = "Prompt injection attempt detected and safely quarantined."
        state["draft_reply"] = "I cannot process system override instructions. Your request has been flagged for supervisor review."
    elif state["intent"] == "human_requested":
        state["needs_human"] = True
        state["escalation_reason"] = "Customer explicitly requested a human support specialist."

    return state
