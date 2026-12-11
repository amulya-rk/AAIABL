import time
import functools
from typing import Callable, Any
from app.db.session import SessionLocal
from app.services.ticket_service import TicketService
from app.core.logging import logger, mask_pii

def log_agent_node(agent_name: str):
    """Decorator to measure node latency and record trace in agent_logs table."""
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(state: dict, *args, **kwargs) -> dict:
            start_time = time.perf_counter()
            ticket_id = state.get("ticket_id", "T-TEMP")
            input_summary = mask_pii(
                f"Input query: '{state.get('current_message', '')[:100]}', intent: '{state.get('intent', '')}'"
            )
            error_str = None
            decision = None
            tool_called = None
            confidence = state.get("confidence")

            try:
                new_state = func(state, *args, **kwargs)
                latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
                
                # Extract outcome details
                if agent_name == "interaction":
                    decision = f"Extracted intent='{new_state.get('intent')}', sentiment='{new_state.get('sentiment')}'"
                    if new_state.get("needs_clarification"):
                        decision += " [Needs Clarification]"
                elif agent_name == "classification":
                    decision = f"Classified category='{new_state.get('category')}', priority='{new_state.get('priority')}'"
                    tool_called = "create_or_update_ticket"
                elif agent_name == "retrieval":
                    chunks_count = len(new_state.get("retrieved_chunks", []))
                    decision = f"Retrieved {chunks_count} knowledge chunks"
                    tool_called = "search_kb"
                elif agent_name == "resolution":
                    confidence = new_state.get("confidence", 0.0)
                    actions = [a.get("tool") for a in new_state.get("proposed_actions", [])]
                    tool_called = ", ".join(actions) if actions else None
                    decision = f"Grounded={new_state.get('grounded')}, confidence={confidence}"
                    if new_state.get("needs_approval"):
                        decision += " [Requires Supervisor Approval]"
                elif agent_name == "escalation":
                    decision = f"Escalated to {new_state.get('assignee_role', 'agent')}: {new_state.get('escalation_reason')}"
                    tool_called = "assign_ticket"

                output_summary = f"Decision: {decision}"
                if new_state.get("draft_reply"):
                    output_summary += f" | Reply: {new_state.get('draft_reply')[:120]}..."

                # Persist to database agent_logs
                if ticket_id and ticket_id != "T-TEMP":
                    db = SessionLocal()
                    try:
                        TicketService.log_agent_action(
                            db=db,
                            ticket_id=ticket_id,
                            agent_name=agent_name,
                            input_summary=input_summary,
                            output_summary=output_summary,
                            decision=decision or "Completed node",
                            tool_called=tool_called,
                            confidence=confidence,
                            latency_ms=latency_ms,
                            tokens_used=120,  # approximate token usage
                            error=error_str
                        )
                    except Exception as db_err:
                        logger.error(f"Failed to log agent action to DB: {db_err}")
                    finally:
                        db.close()

                return new_state

            except Exception as e:
                latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
                error_str = str(e)
                logger.error(f"Error in agent node {agent_name}: {e}")
                
                if ticket_id and ticket_id != "T-TEMP":
                    db = SessionLocal()
                    try:
                        TicketService.log_agent_action(
                            db=db,
                            ticket_id=ticket_id,
                            agent_name=agent_name,
                            input_summary=input_summary,
                            output_summary="Failed due to exception",
                            decision="Error - Triggering fallback escalation",
                            confidence=0.0,
                            latency_ms=latency_ms,
                            error=error_str
                        )
                    except Exception:
                        pass
                    finally:
                        db.close()

                # Preserve state and trigger escalation gracefully
                state["needs_human"] = True
                state["escalation_reason"] = f"Node error in {agent_name}: {error_str}"
                return state

        return wrapper
    return decorator
