from app.agents.state import SupportAgentState
from app.agents.nodes.logger_decorator import log_agent_node
from app.agents.tools import get_order_status_tool, request_refund_tool
from app.services.llm_service import llm_service
from app.db.session import SessionLocal
from app.core.logging import logger

@log_agent_node("resolution")
def resolution_node(state: SupportAgentState) -> SupportAgentState:
    """
    Drafts a grounded answer citing verified knowledge base context.
    Executes permitted read-only tools (order status lookup).
    Queues sensitive actions (refunds) for human approval.
    """
    query = state.get("current_message", "")
    retrieved_chunks = state.get("retrieved_chunks", [])
    entities = state.get("entities", {})
    ticket_id = state.get("ticket_id")
    category = state.get("category", "General")

    db = SessionLocal()
    order_info = None
    try:
        # Check if order number exists in extracted entities
        order_num = entities.get("order_number")
        if order_num:
            order_info = get_order_status_tool(order_num, db)

        resolution = llm_service.generate_grounded_resolution(
            query=query,
            retrieved_chunks=retrieved_chunks,
            order_info=order_info,
            category=category
        )

        state["draft_reply"] = resolution.get("draft_reply", "")
        state["confidence"] = resolution.get("confidence", 0.0)
        state["grounded"] = resolution.get("grounded", False)
        state["proposed_actions"] = resolution.get("proposed_actions", [])
        state["needs_approval"] = resolution.get("needs_approval", False)
        state["sources"] = resolution.get("sources", [])

        # If resolution proposed a sensitive action like refund, register approval record
        if state["needs_approval"] and ticket_id:
            for action in state["proposed_actions"]:
                if action.get("tool") == "request_refund":
                    ord_num = action.get("order_number", order_num or "UNKNOWN")
                    amt = action.get("amount", 0.0)
                    request_refund_tool(
                        ticket_id=ticket_id,
                        order_number=str(ord_num),
                        amount=float(amt),
                        reason=query,
                        db=db
                    )

    finally:
        db.close()

    state["step_count"] = state.get("step_count", 0) + 1
    return state
