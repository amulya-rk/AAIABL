from app.agents.state import SupportAgentState
from app.agents.nodes.logger_decorator import log_agent_node
from app.agents.tools import get_order_status_tool, request_refund_tool, request_cancellation_tool
from app.services.llm_service import llm_service
from app.db.session import SessionLocal
from app.db.models import User
from app.core.logging import logger

@log_agent_node("resolution")
def resolution_node(state: SupportAgentState) -> SupportAgentState:
    """
    Drafts a grounded answer citing verified knowledge base context.
    Executes permitted read-only tools (order status lookup).
    Queues sensitive actions (refunds, cancellations) for human approval.
    """
    query = state.get("current_message", "")
    history = state.get("messages", [])
    if len(query.split()) <= 5 and history:
        prior = [
            m.get("content", "")
            for m in history
            if m.get("sender_type") == "customer" and m.get("content") and m.get("content").strip() != query.strip()
        ]
        if prior:
            query = f"{prior[-1]} {query}"

    retrieved_chunks = state.get("retrieved_chunks", [])
    entities = state.get("entities", {})
    ticket_id = state.get("ticket_id")
    customer_id = state.get("customer_id")
    category = state.get("category", "General")

    db = SessionLocal()
    order_info = None
    try:
        customer = db.query(User).filter(User.id == customer_id).first() if customer_id else None
        enforce_ownership = bool(customer and customer.role == "customer")
        customer_email = customer.email if customer else None

        # Check if order number exists in extracted entities
        order_num = entities.get("order_number")
        if order_num:
            order_info = get_order_status_tool(
                order_num,
                db,
                customer_email=customer_email,
                enforce_ownership=enforce_ownership,
            )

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

        # If resolution proposed a sensitive action (refund or cancellation), register approval record
        if state["needs_approval"] and ticket_id:
            for action in state["proposed_actions"]:
                tool_name = action.get("tool")
                if tool_name == "request_refund":
                    ord_num = action.get("order_number", order_num or "UNKNOWN")
                    amt = action.get("amount", 0.0)
                    request_refund_tool(
                        ticket_id=ticket_id,
                        order_number=str(ord_num),
                        amount=float(amt),
                        reason=query,
                        db=db
                    )
                elif tool_name == "request_cancellation":
                    ord_num = action.get("order_number", order_num or "UNKNOWN")
                    request_cancellation_tool(
                        ticket_id=ticket_id,
                        order_number=str(ord_num),
                        reason=query,
                        db=db
                    )

    finally:
        db.close()

    state["step_count"] = state.get("step_count", 0) + 1
    return state
