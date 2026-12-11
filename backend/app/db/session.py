import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings
from app.core.logging import logger
from app.db.models import Base, User, MockOrder

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Pre-computed bcrypt hashes for instant startup
ADMIN_PW_HASH = "$2b$12$l1G47NCUflsuI/ezC6cPLuUbRdrzrpY/EKL7zqqSj3LBrfL2P3tQC"      # admin123
AGENT_PW_HASH = "$2b$12$NauLUbNN/5eFwis9Rf2KrOGbhpKKalxw8QeVOyBhf1wANs3cPMGgy"      # agent123
CUSTOMER_PW_HASH = "$2b$12$DzBMTnz90toRyvl/NBMp0ur7RmrEJ.yIxXFEthOP9kYb5U8RlTPwC"   # customer123

def init_db():
    """Initializes schema and seeds baseline users and mock business orders."""
    logger.info("Initializing database schema...")
    Base.metadata.create_all(bind=engine)

    db: Session = SessionLocal()
    try:
        # Seed standard users if not present
        admin_user = db.query(User).filter(User.email == "admin@support.com").first()
        if not admin_user:
            admin_user = User(
                id="usr-admin-001",
                name="Sarah Admin",
                email="admin@support.com",
                password_hash=ADMIN_PW_HASH,
                role="admin"
            )
            db.add(admin_user)

        agent_user = db.query(User).filter(User.email == "agent@support.com").first()
        if not agent_user:
            agent_user = User(
                id="usr-agent-001",
                name="Alex Support",
                email="agent@support.com",
                password_hash=AGENT_PW_HASH,
                role="agent"
            )
            db.add(agent_user)

        customer_user = db.query(User).filter(User.email == "customer@example.com").first()
        if not customer_user:
            customer_user = User(
                id="usr-cust-001",
                name="John Customer",
                email="customer@example.com",
                password_hash=CUSTOMER_PW_HASH,
                role="customer"
            )
            db.add(customer_user)

        # Seed mock orders for realistic scenarios (e.g. order #4821)
        order_4821 = db.query(MockOrder).filter(MockOrder.order_number == "4821").first()
        if not order_4821:
            order_4821 = MockOrder(
                order_number="4821",
                customer_email="customer@example.com",
                customer_name="John Customer",
                status="payment_pending",
                amount=149.99,
                items="Wireless Noise-Canceling Headphones (Black)",
                tracking_number=None
            )
            db.add(order_4821)

        order_7742 = db.query(MockOrder).filter(MockOrder.order_number == "7742").first()
        if not order_7742:
            order_7742 = MockOrder(
                order_number="7742",
                customer_email="customer@example.com",
                customer_name="John Customer",
                status="shipped",
                amount=89.50,
                items="Ergonomic Bluetooth Keyboard",
                tracking_number="FEDEX-9284710293"
            )
            db.add(order_7742)

        order_9103 = db.query(MockOrder).filter(MockOrder.order_number == "9103").first()
        if not order_9103:
            order_9103 = MockOrder(
                order_number="9103",
                customer_email="alice@example.com",
                customer_name="Alice Smith",
                status="confirmed",
                amount=299.00,
                items="Smart Home Security Hub Kit",
                tracking_number=None
            )
            db.add(order_9103)

        db.commit()
        from app.services.rag_service import rag_service
        rag_service.sync_default_kb(db)
        logger.info("Database schema initialized and seed data ready.")
    except Exception as e:
        db.rollback()
        logger.error(f"Error seeding database: {e}")
    finally:
        db.close()
