# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""REST API and the live battle dashboard."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from aiarena import __version__
from aiarena.agents import AGENTS, make_agent
from aiarena.agents.qlearning import MODEL_DIR, model_path
from aiarena.env import ATTACKER, DEFENDER, Scenario, list_scenarios
from aiarena.match import play

STATIC_DIR = Path(__file__).parent / "static"
LEADERBOARD_FILE = MODEL_DIR / "leaderboard.json"
CURVE_FILE = MODEL_DIR / "training_curve.json"


class BattleRequest(BaseModel):
    scenario: str = "corporate"
    attacker: str = "q"
    defender: str = "q"
    seed: int | None = Field(default=None, ge=0, le=2**31)


def _available(name: str) -> bool:
    if name == "q":
        return model_path(ATTACKER).exists() and model_path(DEFENDER).exists()
    if name == "llm":
        return importlib.util.find_spec("anthropic") is not None
    return True


def _read_json(path: Path) -> dict:
    if not path.exists():
        raise HTTPException(404, f"{path.name} not found. Run: ai-arena train && ai-arena tournament --save")
    return json.loads(path.read_text(encoding="utf-8"))


def create_app() -> FastAPI:
    app = FastAPI(
        title="Ai-Arena",
        version=__version__,
        description="Attacker and defender AI agents battling on a simulated network. Built by Riyadh Alotaibi.",
        contact={"name": "Riyadh Alotaibi", "url": "https://github.com/RiyadhAlotaibi"},
        license_info={"name": "MIT", "url": "https://github.com/RiyadhAlotaibi/Ai-Arena/blob/main/LICENSE"},
    )

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    @app.get("/api/scenarios")
    def scenarios() -> list[dict]:
        return [Scenario.load(n).to_dict() for n in list_scenarios()]

    @app.get("/api/agents")
    def agents() -> list[dict]:
        return [{"name": n, "description": d, "available": _available(n)} for n, d in AGENTS.items()]

    @app.post("/api/battle")
    def battle(req: BattleRequest) -> dict:
        if req.scenario not in list_scenarios():
            raise HTTPException(404, f"Unknown scenario '{req.scenario}'")
        for name in (req.attacker, req.defender):
            if name not in AGENTS:
                raise HTTPException(422, f"Unknown agent '{name}'")
            if not _available(name):
                raise HTTPException(409, f"Agent '{name}' is not available on this server")
        seed = req.seed if req.seed is not None else int.from_bytes(__import__("os").urandom(3), "big")
        try:
            red = make_agent(req.attacker, ATTACKER, seed)
            blue = make_agent(req.defender, DEFENDER, seed + 1)
        except (FileNotFoundError, RuntimeError) as exc:
            raise HTTPException(409, str(exc)) from exc
        result = play(req.scenario, red, blue, seed=seed)
        return result.to_dict() | {"scenario_info": Scenario.load(req.scenario).to_dict()}

    @app.get("/api/leaderboard")
    def leaderboard() -> dict:
        return _read_json(LEADERBOARD_FILE)

    @app.get("/api/training")
    def training() -> dict:
        return _read_json(CURVE_FILE)

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
