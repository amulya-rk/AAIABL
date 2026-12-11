import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

# ==================== Auth Schemas ====================
class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6)
    role: Optional[str] = "customer"

class UserLogin(BaseModel):
    email: str
    password: str

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    role: str
    created_at: datetime.datetime

class UserBriefOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    role: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

# ==================== Message & Chat Schemas ====================
class ChatMessageCreate(BaseModel):
    content: str = Field(..., min_length=1)
    ticket_id: Optional[str] = None

class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: str
    sender_type: str  # customer, ai, human
    sender_id: Optional[str] = None
    sender_name: Optional[str] = None
    content: str
    sources: List[Dict[str, Any]] = []
    created_at: datetime.datetime

class ChatResponse(BaseModel):
    reply: str
    ticket_id: str
    status: str
    category: str
    priority: str
    sentiment: Optional[str] = None
    intent: Optional[str] = None
    confidence: float
    sources: List[Dict[str, Any]] = []
    needs_human: bool = False
    needs_clarification: bool = False
    escalation_reason: Optional[str] = None

# ==================== Ticket Schemas ====================
class TicketCreate(BaseModel):
    subject: str = Field(..., min_length=3, max_length=255)
    category: Optional[str] = "Other"
    priority: Optional[str] = "Medium"
    initial_message: Optional[str] = None

class TicketUpdate(BaseModel):
    subject: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    intent: Optional[str] = None
    sentiment: Optional[str] = None
    resolved_by: Optional[str] = None

class TicketReplyCreate(BaseModel):
    content: str = Field(..., min_length=1)

class TicketEscalateRequest(BaseModel):
    reason: str = Field(default="Customer requested human specialist.", min_length=1)

class TicketAssignRequest(BaseModel):
    assigned_to: str = Field(..., min_length=1)
    reason: Optional[str] = "Manual assignment by supervisor."

class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: str
    assigned_to: str
    assignee_name: Optional[str] = None
    assigned_by: str
    reason: Optional[str] = None
    status: str
    assigned_at: datetime.datetime

class AgentLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: str
    agent_name: str
    input_summary: Optional[str] = None
    output_summary: Optional[str] = None
    tool_called: Optional[str] = None
    decision: Optional[str] = None
    confidence: Optional[float] = None
    latency_ms: float = 0.0
    tokens_used: int = 0
    error: Optional[str] = None
    created_at: datetime.datetime

class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: str
    action: str
    details: Dict[str, Any] = {}
    requested_by: str
    approved_by: Optional[str] = None
    status: str
    created_at: datetime.datetime
    resolved_at: Optional[datetime.datetime] = None

class ApprovalDecision(BaseModel):
    decision: str  # "approve" | "reject"
    note: Optional[str] = None

class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_id: str
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    subject: str
    category: str
    priority: str
    status: str
    intent: Optional[str] = None
    sentiment: Optional[str] = None
    ai_confidence: float = 0.0
    resolved_by: Optional[str] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    resolved_at: Optional[datetime.datetime] = None
    message_count: int = 0
    assigned_to_name: Optional[str] = None

class TicketDetailOut(TicketOut):
    messages: List[MessageOut] = []
    agent_logs: List[AgentLogOut] = []
    approvals: List[ApprovalOut] = []
    assignments: List[AssignmentOut] = []

# ==================== KB Schemas ====================
class KnowledgeDocCreate(BaseModel):
    title: str = Field(..., min_length=3)
    category: str = "General"
    content: str = Field(..., min_length=10)

class KnowledgeDocOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    source_file: str
    category: str
    chunk_count: int
    created_at: datetime.datetime

class KBSearchRequest(BaseModel):
    query: str
    top_k: int = 4
    category: Optional[str] = None

class KBSearchResult(BaseModel):
    document_id: str
    title: str
    category: str
    snippet: str
    score: float

# ==================== Analytics Schemas ====================
class MetricsSummary(BaseModel):
    total_tickets: int
    open_tickets: int
    ai_resolved_count: int
    human_resolved_count: int
    escalated_count: int
    ai_resolution_rate: float
    avg_confidence: float
    avg_response_time_ms: float
    category_distribution: Dict[str, int]
    priority_distribution: Dict[str, int]
    status_distribution: Dict[str, int]
