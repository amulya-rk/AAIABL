import datetime
import json
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import desc, func, or_
from app.db.models import (
    Ticket, ConversationMessage, TicketAssignment, AgentLog, User, Approval
)
from app.schemas import TicketUpdate
from app.core.logging import logger, mask_pii

class TicketService:
    @staticmethod
    def generate_next_ticket_id(db: Session) -> str:
        existing_ids = [row[0] for row in db.query(Ticket.id).all()]
        max_num = 1000
        for tid in existing_ids:
            if tid and tid.startswith("T-"):
                try:
                    num = int(tid.split("-", 1)[1])
                    if num > max_num:
                        max_num = num
                except ValueError:
                    pass
        return f"T-{max_num + 1}"

    @classmethod
    def create_ticket(
        cls,
        db: Session,
        customer_id: str,
        subject: str,
        category: str = "Other",
        priority: str = "Medium",
        initial_message: Optional[str] = None,
        intent: Optional[str] = None,
        sentiment: Optional[str] = "neutral",
        ai_confidence: float = 0.0
    ) -> Ticket:
        ticket_id = cls.generate_next_ticket_id(db)
        ticket = Ticket(
            id=ticket_id,
            customer_id=customer_id,
            subject=subject,
            category=category,
            priority=priority,
            status="new",
            intent=intent,
            sentiment=sentiment,
            ai_confidence=ai_confidence,
            created_at=datetime.datetime.now(datetime.timezone.utc),
            updated_at=datetime.datetime.now(datetime.timezone.utc)
        )
        db.add(ticket)
        db.commit()
        db.refresh(ticket)

        if initial_message:
            cls.add_message(
                db=db,
                ticket_id=ticket.id,
                sender_type="customer",
                sender_id=customer_id,
                content=initial_message
            )

        logger.info(f"Created Ticket {ticket.id} for customer {customer_id}")
        return ticket

    @staticmethod
    def get_ticket(db: Session, ticket_id: str) -> Optional[Ticket]:
        return (
            db.query(Ticket)
            .options(
                selectinload(Ticket.customer),
                selectinload(Ticket.messages).selectinload(ConversationMessage.sender),
                selectinload(Ticket.agent_logs),
                selectinload(Ticket.approvals),
                selectinload(Ticket.assignments).selectinload(TicketAssignment.assignee),
            )
            .filter(Ticket.id == ticket_id)
            .first()
        )

    @staticmethod
    def list_tickets(
        db: Session,
        current_user: User,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        category: Optional[str] = None,
        search: Optional[str] = None,
        resolved_by: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Ticket]:
        query = db.query(Ticket).options(
            selectinload(Ticket.customer),
            selectinload(Ticket.messages),
            selectinload(Ticket.assignments).selectinload(TicketAssignment.assignee),
        )

        # Row-level ownership check: customers only see their own tickets
        if current_user.role == "customer":
            query = query.filter(Ticket.customer_id == current_user.id)

        if status:
            query = query.filter(Ticket.status == status)
        if priority:
            query = query.filter(Ticket.priority == priority)
        if category:
            query = query.filter(Ticket.category == category)
        if resolved_by:
            query = query.filter(Ticket.resolved_by == resolved_by)
        if search:
            query = query.filter(
                or_(
                    Ticket.id.ilike(f"%{search}%"),
                    Ticket.subject.ilike(f"%{search}%"),
                    Ticket.intent.ilike(f"%{search}%")
                )
            )

        return query.order_by(desc(Ticket.created_at)).offset(offset).limit(limit).all()

    @classmethod
    def update_ticket(cls, db: Session, ticket_id: str, update_data: TicketUpdate) -> Optional[Ticket]:
        ticket = cls.get_ticket(db, ticket_id)
        if not ticket:
            return None

        update_dict = update_data.model_dump(exclude_unset=True)
        for key, value in update_dict.items():
            setattr(ticket, key, value)

        if "status" in update_dict and update_dict["status"] in ["resolved", "closed"] and not ticket.resolved_at:
            ticket.resolved_at = datetime.datetime.now(datetime.timezone.utc)

        ticket.updated_at = datetime.datetime.now(datetime.timezone.utc)
        db.commit()
        db.refresh(ticket)
        logger.info(f"Updated Ticket {ticket_id}: {update_dict}")
        return ticket

    @staticmethod
    def add_message(
        db: Session,
        ticket_id: str,
        sender_type: str,
        content: str,
        sender_id: Optional[str] = None,
        sources: Optional[List[Dict[str, Any]]] = None
    ) -> ConversationMessage:
        msg = ConversationMessage(
            ticket_id=ticket_id,
            sender_type=sender_type,
            sender_id=sender_id,
            content=content,
            sources=json.dumps(sources or []),
            created_at=datetime.datetime.now(datetime.timezone.utc)
        )
        db.add(msg)
        
        # Touch ticket updated_at
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if ticket:
            ticket.updated_at = datetime.datetime.now(datetime.timezone.utc)
        
        db.commit()
        db.refresh(msg)
        return msg

    @staticmethod
    def assign_ticket(
        db: Session,
        ticket_id: str,
        assigned_to: str,
        assigned_by: str = "ai",
        reason: Optional[str] = None
    ) -> TicketAssignment:
        # Mark prior active assignments on this ticket as reassigned
        db.query(TicketAssignment).filter(
            TicketAssignment.ticket_id == ticket_id,
            TicketAssignment.status == "active",
        ).update({"status": "reassigned"})

        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if ticket:
            if ticket.status not in ["resolved", "closed"]:
                ticket.status = "assigned"
            ticket.updated_at = datetime.datetime.now(datetime.timezone.utc)

        assignment = TicketAssignment(
            ticket_id=ticket_id,
            assigned_to=assigned_to,
            assigned_by=assigned_by,
            reason=reason,
            status="active",
            assigned_at=datetime.datetime.now(datetime.timezone.utc)
        )
        db.add(assignment)
        db.commit()
        db.refresh(assignment)
        logger.info(f"Assigned Ticket {ticket_id} to user {assigned_to} by {assigned_by}")
        return assignment

    @staticmethod
    def select_least_loaded_staff(db: Session, preferred_role: str = "agent") -> Optional[User]:
        """Select the staff member with the lowest active ticket workload."""
        candidates = db.query(User).filter(User.role == preferred_role).all()
        if not candidates:
            candidates = db.query(User).filter(User.role.in_(["agent", "admin"])).all()
        if not candidates:
            return None

        workload_rows = (
            db.query(TicketAssignment.assigned_to, func.count(TicketAssignment.id))
            .join(Ticket, Ticket.id == TicketAssignment.ticket_id)
            .filter(
                TicketAssignment.status == "active",
                Ticket.status.notin_(["resolved", "closed"]),
            )
            .group_by(TicketAssignment.assigned_to)
            .all()
        )
        workload_map = {uid: cnt for uid, cnt in workload_rows}
        candidates.sort(key=lambda u: workload_map.get(u.id, 0))
        return candidates[0]

    @staticmethod
    def log_agent_action(
        db: Session,
        ticket_id: str,
        agent_name: str,
        input_summary: str,
        output_summary: str,
        decision: str,
        tool_called: Optional[str] = None,
        confidence: Optional[float] = None,
        latency_ms: float = 0.0,
        tokens_used: int = 0,
        error: Optional[str] = None
    ) -> AgentLog:
        safe_in = mask_pii(input_summary)[:1000] if input_summary else None
        safe_out = mask_pii(output_summary)[:1000] if output_summary else None
        log = AgentLog(
            ticket_id=ticket_id,
            agent_name=agent_name,
            input_summary=safe_in,
            output_summary=safe_out,
            tool_called=tool_called,
            decision=decision,
            confidence=confidence,
            latency_ms=latency_ms,
            tokens_used=tokens_used,
            error=error,
            created_at=datetime.datetime.now(datetime.timezone.utc)
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    @staticmethod
    def get_metrics_summary(db: Session) -> Dict[str, Any]:
        total_tickets = db.query(Ticket).count()
        open_tickets = db.query(Ticket).filter(Ticket.status.in_([
            "new", "classified", "in_progress_ai", "awaiting_customer_confirmation",
            "escalated", "assigned", "in_progress_human"
        ])).count()
        
        ai_resolved = db.query(Ticket).filter(Ticket.resolved_by == "ai").count()
        human_resolved = db.query(Ticket).filter(Ticket.resolved_by == "human").count()
        escalated = db.query(Ticket).filter(Ticket.status.in_(["escalated", "assigned", "in_progress_human"])).count()
        
        rate = round((ai_resolved / max(total_tickets, 1)) * 100, 1)

        # Average confidence
        avg_conf_res = db.query(func.avg(Ticket.ai_confidence)).scalar()
        avg_confidence = round(float(avg_conf_res or 0.0), 2)

        # Average latency from agent_logs
        avg_lat_res = db.query(func.avg(AgentLog.latency_ms)).scalar()
        avg_latency = round(float(avg_lat_res or 0.0), 1)

        # Category breakdown
        cat_counts = {}
        for cat, count in db.query(Ticket.category, func.count(Ticket.id)).group_by(Ticket.category).all():
            cat_counts[cat or "Other"] = count

        # Priority breakdown
        pri_counts = {}
        for pri, count in db.query(Ticket.priority, func.count(Ticket.id)).group_by(Ticket.priority).all():
            pri_counts[pri or "Medium"] = count

        # Status breakdown
        stat_counts = {}
        for stat, count in db.query(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status).all():
            stat_counts[stat] = count

        return {
            "total_tickets": total_tickets,
            "open_tickets": open_tickets,
            "ai_resolved_count": ai_resolved,
            "human_resolved_count": human_resolved,
            "escalated_count": escalated,
            "ai_resolution_rate": rate,
            "avg_confidence": avg_confidence,
            "avg_response_time_ms": avg_latency,
            "category_distribution": cat_counts,
            "priority_distribution": pri_counts,
            "status_distribution": stat_counts
        }
