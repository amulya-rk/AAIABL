from app.agents.state import SupportAgentState
from app.agents.nodes.logger_decorator import log_agent_node
from app.agents.tools import search_kb_tool
from app.core.logging import logger

@log_agent_node("retrieval")
def retrieval_node(state: SupportAgentState) -> SupportAgentState:
    """
    Performs vector and semantic search over ChromaDB knowledge base
    for relevant policy and FAQ chunks.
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

    category = state.get("category")
    
    # Retrieve top 4 relevant chunks
    chunks = search_kb_tool(query=query, top_k=4, category=category)
    state["retrieved_chunks"] = chunks
    state["step_count"] = state.get("step_count", 0) + 1
    
    logger.info(f"Retrieved {len(chunks)} chunks for query '{query[:50]}'")
    return state
