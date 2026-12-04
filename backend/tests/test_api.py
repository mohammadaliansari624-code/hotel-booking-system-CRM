import os
import pytest
from fastapi.testclient import TestClient

# Importing app requires backend/.env to exist, as documented in README.
from app.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["version"] == "0.3.0"


def test_me_requires_authentication():
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
