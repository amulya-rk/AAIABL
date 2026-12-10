import datetime
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from app.db.models import MockOrder, Approval, Ticket
from app.core.logging import logger

class OrderService:
    @staticmethod
    def get_order_status(db: Session, order_number: str) -> Optional[Dict[str, Any]]:
        """Look up order details from mock business database."""
        clean_num = order_number.strip().lstrip("#")
        order = db.query(MockOrder).filter(MockOrder.order_number == clean_num).first()
        if not order:
            logger.warning(f"Order #{clean_num} not found in database.")
            return None
        return {
            "order_number": order.order_number,
            "customer_name": order.customer_name,
            "customer_email": order.customer_email,
            "status": order.status,
            "amount": order.amount,
            "items": order.items,
            "tracking_number": order.tracking_number,
            "created_at": order.created_at.isoformat() if order.created_at else None
        }

    @staticmethod
    def request_refund(db: Session, ticket_id: str, order_number: str, amount: float, reason: str) -> Approval:
        """Creates an approval request for a sensitive refund action."""
        approval = Approval(
            ticket_id=ticket_id,
            action="refund",
            details=f'{{"order_number": "{order_number}", "amount": {amount}, "reason": "{reason}"}}',
            requested_by="ai",
            status="pending"
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        logger.info(f"Created refund approval #{approval.id} for ticket {ticket_id}, order #{order_number}")
        return approval

    @staticmethod
    def request_cancellation(db: Session, ticket_id: str, order_number: str, reason: str) -> Approval:
        """Creates an approval request for order cancellation if outside auto-cancel window."""
        approval = Approval(
            ticket_id=ticket_id,
            action="order_cancellation",
            details=f'{{"order_number": "{order_number}", "reason": "{reason}"}}',
            requested_by="ai",
            status="pending"
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        logger.info(f"Created cancellation approval #{approval.id} for ticket {ticket_id}, order #{order_number}")
        return approval
