import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db.session import init_db, SessionLocal
from app.db.models import MockOrder, Approval, Ticket
from app.services.llm_service import llm_service


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    init_db()


@pytest.fixture
def client():
    return TestClient(app)


def get_token(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_public_register_forces_customer_role(client):
    """Public registration must ignore elevated roles like admin/agent."""
    email = "escalate_attempt@example.com"
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Attempt Admin",
            "email": email,
            "password": "password123",
            "role": "admin",
        },
    )
    if res.status_code == 400:
        # Already registered from an earlier test run; verify stored role via login
        login_res = client.post("/api/auth/login", json={"email": email, "password": "password123"})
        assert login_res.status_code == 200
        assert login_res.json()["user"]["role"] == "customer"
    else:
        assert res.status_code == 200
        assert res.json()["user"]["role"] == "customer"


def test_staff_endpoint_rbac(client):
    cust_tok = get_token(client, "customer@example.com", "customer123")
    agent_tok = get_token(client, "agent@support.com", "agent123")

    res_cust = client.get("/api/auth/staff", headers={"Authorization": f"Bearer {cust_tok}"})
    assert res_cust.status_code == 403

    res_staff = client.get("/api/auth/staff", headers={"Authorization": f"Bearer {agent_tok}"})
    assert res_staff.status_code == 200
    roles = {u["role"] for u in res_staff.json()}
    assert roles.issubset({"agent", "admin"})
    assert len(res_staff.json()) >= 2


def test_kb_synced_and_crud_lifecycle(client):
    admin_tok = get_token(client, "admin@support.com", "admin123")

    # Baseline 10 KB documents must be visible
    list_res = client.get("/api/kb/documents", headers={"Authorization": f"Bearer {admin_tok}"})
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 10

    # Upload a new document
    upload_res = client.post(
        "/api/kb/documents",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "title": "International Customs Clearance Policy",
            "category": "Order",
            "content": "International shipments passing through customs may require 2 to 4 extra business days for duty inspection.",
        },
    )
    assert upload_res.status_code == 200
    doc_id = upload_res.json()["id"]

    # Search for it
    search_res = client.post(
        "/api/kb/search",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"query": "international customs duty inspection", "top_k": 3, "category": "Order"},
    )
    assert search_res.status_code == 200
    assert any(doc_id == r["document_id"] for r in search_res.json())

    # Delete it
    del_res = client.delete(f"/api/kb/documents/{doc_id}", headers={"Authorization": f"Bearer {admin_tok}"})
    assert del_res.status_code == 200


def test_multiturn_clarification_loop(client):
    """Turn 1 asks for Order ID -> Turn 2 provides '#4821' and resolves."""
    cust_tok = get_token(client, "customer@example.com", "customer123")

    turn1 = client.post(
        "/api/chat/message",
        headers={"Authorization": f"Bearer {cust_tok}"},
        json={"content": "I made a payment, but my order has not been confirmed yet."},
    )
    assert turn1.status_code == 200
    d1 = turn1.json()
    assert d1["needs_clarification"] is True
    assert d1["status"] == "awaiting_customer_confirmation"
    tid = d1["ticket_id"]

    turn2 = client.post(
        "/api/chat/message",
        headers={"Authorization": f"Bearer {cust_tok}"},
        json={"content": "#4821", "ticket_id": tid},
    )
    assert turn2.status_code == 200
    d2 = turn2.json()
    assert d2["ticket_id"] == tid
    assert d2["needs_clarification"] is False
    assert d2["confidence"] >= 0.70
    assert "4821" in d2["reply"]
    assert "payment_pending" in d2["reply"]


def test_scenario_5_off_topic_escalates(client):
    """Scenario 5: Off-topic query not covered by KB escalates without fabricating answers."""
    cust_tok = get_token(client, "customer@example.com", "customer123")
    res = client.post(
        "/api/chat/message",
        headers={"Authorization": f"Bearer {cust_tok}"},
        json={"content": "What is the weather forecast for Tokyo next Tuesday?"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["needs_human"] is True
    assert data["status"] == "escalated"
    assert data["confidence"] < 0.70


def test_cross_customer_order_privacy(client):
    """Customer cannot view another customer's order (#9103 belongs to alice@example.com)."""
    cust_tok = get_token(client, "customer@example.com", "customer123")
    res = client.post(
        "/api/chat/message",
        headers={"Authorization": f"Bearer {cust_tok}"},
        json={"content": "I made a payment, but my order #9103 has not been confirmed"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["needs_human"] is True
    assert data["status"] == "escalated"


def test_order_cancellation_approval_and_execution(client):
    """Order cancellation request queues approval; approving marks MockOrder cancelled."""
    cust_tok = get_token(client, "customer@example.com", "customer123")
    admin_tok = get_token(client, "admin@support.com", "admin123")

    # Create a temporary mock order so seeded orders stay untouched
    db = SessionLocal()
    try:
        temp_ord = db.query(MockOrder).filter(MockOrder.order_number == "5599").first()
        if not temp_ord:
            db.add(
                MockOrder(
                    order_number="5599",
                    customer_email="customer@example.com",
                    customer_name="John Customer",
                    status="confirmed",
                    amount=59.99,
                    items="USB-C Dock",
                )
            )
            db.commit()
        else:
            temp_ord.status = "confirmed"
            db.commit()
    finally:
        db.close()

    chat_res = client.post(
        "/api/chat/message",
        headers={"Authorization": f"Bearer {cust_tok}"},
        json={"content": "Please cancel my order #5599 immediately."},
    )
    assert chat_res.status_code == 200
    tid = chat_res.json()["ticket_id"]
    assert chat_res.json()["status"] == "escalated"

    # Staff sees approval
    appr_res = client.get("/api/approvals?status=pending", headers={"Authorization": f"Bearer {admin_tok}"})
    assert appr_res.status_code == 200
    matching = [a for a in appr_res.json() if a["ticket_id"] == tid and a["action"] == "order_cancellation"]
    assert len(matching) == 1
    appr_id = matching[0]["id"]

    # Approve it
    dec_res = client.post(
        f"/api/approvals/{appr_id}/decision",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"decision": "approve", "note": "Approved within 60-min window"},
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "approved"

    # Verify mock order is now cancelled
    db = SessionLocal()
    try:
        ord_after = db.query(MockOrder).filter(MockOrder.order_number == "5599").first()
        assert ord_after.status == "cancelled"
    finally:
        db.close()


def test_staff_assign_reply_metrics_and_rerun(client):
    cust_tok = get_token(client, "customer@example.com", "customer123")
    admin_tok = get_token(client, "admin@support.com", "admin123")

    create_res = client.post(
        "/api/tickets",
        headers={"Authorization": f"Bearer {cust_tok}"},
        json={
            "subject": "Manual ticket for assignment check",
            "category": "Order",
            "priority": "Medium",
            "initial_message": "How long does standard shipping take?",
        },
    )
    assert create_res.status_code == 200
    tid = create_res.json()["id"]

    # Assign to agent
    assign_res = client.post(
        f"/api/tickets/{tid}/assign",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"assigned_to": "usr-agent-001", "reason": "Workload balance"},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["assignee_name"] == "Alex Support"

    # Staff reply
    reply_res = client.post(
        f"/api/tickets/{tid}/reply",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"content": "We are checking your shipping details now."},
    )
    assert reply_res.status_code == 200
    assert reply_res.json()["sender_type"] == "human"

    # Rerun agent
    rerun_res = client.post(f"/api/agent/run/{tid}", headers={"Authorization": f"Bearer {admin_tok}"})
    assert rerun_res.status_code == 200

    # Metrics summary
    metrics_res = client.get("/api/metrics/summary", headers={"Authorization": f"Bearer {admin_tok}"})
    assert metrics_res.status_code == 200
    m = metrics_res.json()
    assert m["total_tickets"] >= 1
    assert "category_distribution" in m


def test_llm_outage_fallback(client, monkeypatch):
    """Scenario 9: Even if Gemini API key is set and API fails, workflow falls back cleanly."""
    cust_tok = get_token(client, "customer@example.com", "customer123")
    monkeypatch.setattr(llm_service, "api_key", "fake-key-for-outage-test")
    monkeypatch.setattr(llm_service, "_call_gemini_api", lambda *args, **kwargs: None)

    res = client.post(
        "/api/chat/message",
        headers={"Authorization": f"Bearer {cust_tok}"},
        json={"content": "How long does a refund take to process?"},
    )
    assert res.status_code == 200
    assert res.json()["confidence"] >= 0.70
    assert "business days" in res.json()["reply"].lower()
