import json
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from app.db.models import MockOrder, Approval
from app.core.logging import logger


class OrderService:
    @staticmethod
    def get_order_status(
        db: Session,
        order_number: str,
        customer_email: Optional[str] = None,
        enforce_ownership: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """Look up order details from mock business database."""
        clean_num = order_number.strip().lstrip("#")
        order = db.query(MockOrder).filter(MockOrder.order_number == clean_num).first()
        if not order:
            logger.warning(f"Order #{clean_num} not found in database.")
            return None

        if enforce_ownership and customer_email and order.customer_email.lower() != customer_email.lower():
            logger.warning(f"Order #{clean_num} access denied for customer email mismatch.")
            return {"access_denied": True, "order_number": order.order_number}

        return {
            "order_number": order.order_number,
            "customer_name": order.customer_name,
            "customer_email": order.customer_email,
            "status": order.status,
            "amount": order.amount,
            "items": order.items,
            "tracking_number": order.tracking_number,
            "created_at": order.created_at.isoformat() if order.created_at else None,
        }

    @staticmethod
    def _create_approval_if_absent(
        db: Session,
        ticket_id: str,
        action: str,
        details: Dict[str, Any],
    ) -> Approval:
        existing = (
            db.query(Approval)
            .filter(
                Approval.ticket_id == ticket_id,
                Approval.action == action,
                Approval.status == "pending",
            )
            .first()
        )
        if existing:
            return existing

        approval = Approval(
            ticket_id=ticket_id,
            action=action,
            details=json.dumps(details),
            requested_by="ai",
            status="pending",
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        return approval

    @classmethod
    def request_refund(cls, db: Session, ticket_id: str, order_number: str, amount: float, reason: str) -> Approval:
        """Creates an approval request for a sensitive refund action."""
        approval = cls._create_approval_if_absent(
            db=db,
            ticket_id=ticket_id,
            action="refund",
            details={
                "order_number": order_number,
                "amount": float(amount),
                "reason": reason[:500],
            },
        )
        logger.info(f"Refund approval #{approval.id} ready for ticket {ticket_id}, order #{order_number}")
        return approval

    @classmethod
    def request_cancellation(cls, db: Session, ticket_id: str, order_number: str, reason: str) -> Approval:
        """Creates an approval request for order cancellation."""
        approval = cls._create_approval_if_absent(
            db=db,
            ticket_id=ticket_id,
            action="order_cancellation",
            details={
                "order_number": order_number,
                "reason": reason[:500],
            },
        )
        logger.info(f"Cancellation approval #{approval.id} ready for ticket {ticket_id}, order #{order_number}")
        return approval
