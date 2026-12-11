import uuid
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

def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_login_seeded_users(client):
    # Test customer login
    res = client.post("/api/auth/login", json={"email": "customer@example.com", "password": "customer123"})
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert data["user"]["role"] == "customer"

    # Test staff agent login
    res_agent = client.post("/api/auth/login", json={"email": "agent@support.com", "password": "agent123"})
    assert res_agent.status_code == 200
    assert res_agent.json()["user"]["role"] == "agent"

    # Test admin login
    res_admin = client.post("/api/auth/login", json={"email": "admin@support.com", "password": "admin123"})
    assert res_admin.status_code == 200
    assert res_admin.json()["user"]["role"] == "admin"

def test_customer_registration(client):
    unique_email = f"david.test.{uuid.uuid4().hex[:8]}@example.com"
    res = client.post("/api/auth/register", json={
        "name": "David Tester",
        "email": unique_email,
        "password": "securepassword123",
        "role": "customer"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["user"]["email"] == unique_email
    assert "access_token" in data

    # Duplicate email must return 400
    dup = client.post("/api/auth/register", json={
        "name": "David Tester",
        "email": unique_email,
        "password": "securepassword123",
        "role": "customer"
    })
    assert dup.status_code == 400
