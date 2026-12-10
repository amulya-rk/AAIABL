from typing import List, Dict, Any, Optional, TypedDict

class SupportAgentState(TypedDict, total=False):
    ticket_id: str
    customer_id: str
    messages: List[Dict[str, Any]]
    current_message: str
    intent: str
    entities: Dict[str, Any]
    category: str
    priority: str
    sentiment: str
    needs_clarification: bool
    clarification_prompt: Optional[str]
    retrieved_chunks: List[Dict[str, Any]]
    draft_reply: str
    confidence: float
    grounded: bool
    proposed_actions: List[Dict[str, Any]]
    needs_approval: bool
    needs_human: bool
    escalation_reason: Optional[str]
    assignee_role: Optional[str]
    sources: List[Dict[str, Any]]
    step_count: int
    ticket_status: str
    error: Optional[str]
