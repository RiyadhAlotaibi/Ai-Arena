# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

from fastapi.testclient import TestClient

from aiarena.api import create_app

client = TestClient(create_app())


def test_dashboard_and_health():
    assert client.get("/api/health").json()["status"] == "ok"
    page = client.get("/")
    assert page.status_code == 200 and "Riyadh Alotaibi" in page.text


def test_scenarios_and_agents():
    names = {s["name"] for s in client.get("/api/scenarios").json()}
    assert {"corporate", "startup", "cloud"} <= names
    agents = {a["name"]: a for a in client.get("/api/agents").json()}
    assert agents["heuristic"]["available"] and agents["q"]["available"]


def test_battle_returns_replay():
    res = client.post("/api/battle", json={"scenario": "startup", "attacker": "q", "defender": "heuristic", "seed": 11})
    assert res.status_code == 200
    data = res.json()
    assert data["winner"] in {"attacker", "defender"}
    assert len(data["frames"]) == data["ticks"] + 1
    again = client.post("/api/battle", json={"scenario": "startup", "attacker": "q", "defender": "heuristic", "seed": 11}).json()
    assert again["winner"] == data["winner"] and again["ticks"] == data["ticks"]


def test_battle_validation():
    assert client.post("/api/battle", json={"scenario": "nope"}).status_code == 404
    assert client.post("/api/battle", json={"attacker": "nope"}).status_code == 422


def test_leaderboard_and_training_files():
    assert client.get("/api/leaderboard").json()["leaderboard"]
    assert client.get("/api/training").json()["curve"]
