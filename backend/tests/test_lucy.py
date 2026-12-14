from fastapi.testclient import TestClient

from app.main import app


def test_lucy_endpoints():
    with TestClient(app) as client:
        login_res = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "Admin@123"},
        )
        assert login_res.status_code == 200
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        home_res = client.get("/api/v1/lucy/home", headers=headers)
        assert home_res.status_code == 200
        home_data = home_res.json()
        assert home_data["mode"] == "free-local"
        assert "suggestions" in home_data

        insights_res = client.get("/api/v1/lucy/insights", headers=headers)
        assert insights_res.status_code == 200
        insights_data = insights_res.json()
        assert 0 <= insights_data["health_score"] <= 100

        chat_res = client.post(
            "/api/v1/lucy/chat",
            json={"message": "Which goats are ready for sale?"},
            headers=headers,
        )
        assert chat_res.status_code == 200
        chat_data = chat_res.json()
        assert chat_data["conversation_id"] > 0
        assert chat_data["message"]["role"] == "lucy"
        assert len(chat_data["message"]["content"]) > 10

        opts_res = client.get("/api/v1/lucy/form-options", headers=headers)
        assert opts_res.status_code == 200
        opts_data = opts_res.json()
        assert "seasons" in opts_data and "cages" in opts_data and "goats" in opts_data

        create_res = client.post(
            "/api/v1/lucy/chat",
            json={"message": "Add 1500 feed expense today"},
            headers=headers,
        )
        assert create_res.status_code == 200
        draft = create_res.json()["message"]["draft_action"]
        assert draft["entity"] == "expense"
        assert draft["prefill"]["amount"] == 1500.0
        assert draft["prefill"]["category"] == "Feed expenses"
