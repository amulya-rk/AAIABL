import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db.session import init_db

@pytest.fixture(scope="module", autouse=True)
def setup_database():
    init_db()

@pytest.fixture
def client():
    return TestClient(app)

def get_auth_token(client, email, password):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    return res.json()["access_token"]

def test_customer_ticket_isolation(client):
    cust_token = get_auth_token(client, "customer@example.com", "customer123")
    agent_token = get_auth_token(client, "agent@support.com", "agent123")

    # Customer creates a ticket
    create_res = client.post(
        "/api/tickets",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={
            "subject": "Need help with package delivery",
            "category": "Order",
            "priority": "Medium",
            "initial_message": "Where is my parcel?"
        }
    )
    assert create_res.status_code == 200
    ticket_id = create_res.json()["id"]

    # Customer lists tickets
    cust_list = client.get("/api/tickets", headers={"Authorization": f"Bearer {cust_token}"})
    assert cust_list.status_code == 200
    ticket_ids = [t["id"] for t in cust_list.json()]
    assert ticket_id in ticket_ids

    # Staff agent lists tickets and sees all tickets
    agent_list = client.get("/api/tickets", headers={"Authorization": f"Bearer {agent_token}"})
    assert agent_list.status_code == 200
    assert any(t["id"] == ticket_id for t in agent_list.json())

def test_ticket_detail_and_agent_logs(client):
    cust_token = get_auth_token(client, "customer@example.com", "customer123")
    
    # Send a message via chat endpoint to trigger agent
    chat_res = client.post(
        "/api/chat/message",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={"content": "How long does a refund take?"}
    )
    assert chat_res.status_code == 200
    data = chat_res.json()
    ticket_id = data["ticket_id"]

    # Customer reads ticket detail
    detail_res = client.get(f"/api/tickets/{ticket_id}", headers={"Authorization": f"Bearer {cust_token}"})
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["messages"]) >= 2  # Customer message + AI reply
    assert len(detail["agent_logs"]) >= 1  # Agent execution logs
