import datetime
import uuid
import json
from typing import Optional, List
from sqlalchemy import (
    Column, String, Text, Integer, Float, DateTime, ForeignKey, Boolean
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

def get_utc_now():
    return datetime.datetime.now(datetime.timezone.utc)

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="customer")  # customer, agent, admin
    created_at = Column(DateTime, default=get_utc_now)

    # Relationships
    tickets = relationship("Ticket", back_populates="customer", foreign_keys="Ticket.customer_id")
    assigned_tickets = relationship("TicketAssignment", back_populates="assignee")


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(String(32), primary_key=True)  # e.g. T-1001
    customer_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    subject = Column(String(255), nullable=False)
    category = Column(String(50), default="Other")  # Payment, Order, Account, Technical, Other
    priority = Column(String(20), default="Medium")  # Low, Medium, High, Urgent
    status = Column(String(50), default="new")
    # Statuses: new, classified, in_progress_ai, awaiting_customer_confirmation,
    #           escalated, assigned, in_progress_human, resolved, closed
    intent = Column(String(100), nullable=True)
    sentiment = Column(String(50), default="neutral")  # positive, neutral, worried, angry, frustrated
    ai_confidence = Column(Float, default=0.0)
    resolved_by = Column(String(20), nullable=True)  # ai, human, None
    created_at = Column(DateTime, default=get_utc_now)
    updated_at = Column(DateTime, default=get_utc_now, onupdate=get_utc_now)
    resolved_at = Column(DateTime, nullable=True)

    # Relationships
    customer = relationship("User", back_populates="tickets", foreign_keys=[customer_id])
    messages = relationship("ConversationMessage", back_populates="ticket", cascade="all, delete-orphan", order_by="ConversationMessage.created_at")
    assignments = relationship("TicketAssignment", back_populates="ticket", cascade="all, delete-orphan")
    agent_logs = relationship("AgentLog", back_populates="ticket", cascade="all, delete-orphan", order_by="AgentLog.created_at")
    approvals = relationship("Approval", back_populates="ticket", cascade="all, delete-orphan")


class ConversationMessage(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(String(32), ForeignKey("tickets.id"), nullable=False, index=True)
    sender_type = Column(String(20), nullable=False)  # customer, ai, human
    sender_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    content = Column(Text, nullable=False)
    sources = Column(Text, default="[]")  # JSON string of cited sources
    created_at = Column(DateTime, default=get_utc_now)

    # Relationships
    ticket = relationship("Ticket", back_populates="messages")
    sender = relationship("User")

    @property
    def sources_list(self):
        try:
            return json.loads(self.sources) if self.sources else []
        except Exception:
            return []


class TicketAssignment(Base):
    __tablename__ = "ticket_assignments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(String(32), ForeignKey("tickets.id"), nullable=False, index=True)
    assigned_to = Column(String(36), ForeignKey("users.id"), nullable=False)
    assigned_by = Column(String(20), default="ai")  # ai, admin
    reason = Column(Text, nullable=True)
    status = Column(String(20), default="active")  # active, completed, reassigned
    assigned_at = Column(DateTime, default=get_utc_now)

    ticket = relationship("Ticket", back_populates="assignments")
    assignee = relationship("User", back_populates="assigned_tickets")


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(255), nullable=False)
    source_file = Column(String(255), nullable=False)
    category = Column(String(50), default="General")
    chunk_count = Column(Integer, default=0)
    uploaded_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=get_utc_now)


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(String(32), ForeignKey("tickets.id"), nullable=False, index=True)
    agent_name = Column(String(50), nullable=False)  # interaction, classification, retrieval, resolution, escalation, supervisor
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    tool_called = Column(String(100), nullable=True)
    decision = Column(String(255), nullable=True)
    confidence = Column(Float, nullable=True)
    latency_ms = Column(Float, default=0.0)
    tokens_used = Column(Integer, default=0)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=get_utc_now)

    ticket = relationship("Ticket", back_populates="agent_logs")


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(String(32), ForeignKey("tickets.id"), nullable=False, index=True)
    action = Column(String(50), nullable=False)  # refund, order_cancellation, account_change, data_deletion
    details = Column(Text, default="{}")  # JSON metadata
    requested_by = Column(String(20), default="ai")
    approved_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    status = Column(String(20), default="pending")  # pending, approved, rejected
    created_at = Column(DateTime, default=get_utc_now)
    resolved_at = Column(DateTime, nullable=True)

    ticket = relationship("Ticket", back_populates="approvals")
    approver = relationship("User")

    @property
    def details_dict(self):
        try:
            return json.loads(self.details) if self.details else {}
        except Exception:
            return {}


class MockOrder(Base):
    __tablename__ = "mock_orders"

    order_number = Column(String(32), primary_key=True)  # e.g. "4821"
    customer_email = Column(String(255), nullable=False)
    customer_name = Column(String(100), nullable=False)
    status = Column(String(50), default="payment_pending")  # payment_pending, confirmed, processing, shipped, delivered, cancelled
    amount = Column(Float, default=0.0)
    items = Column(Text, default="Item description")
    tracking_number = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=get_utc_now)
