from fastapi.testclient import TestClient
import os
os.environ["ENABLE_EVAL"]="true"
from app.main import app
def test_health():
    c=TestClient(app)
    assert c.get("/health").json()["ok"] is True
def test_ui():
    c=TestClient(app)
    assert "Dellivery Support" in c.get("/").text
