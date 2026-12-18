# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""LLM agent: Claude reads the battlefield and picks one move, explaining why.

Optional. Install with `pip install "ai-arena[llm]"` and sign in with `ant auth login`
(or set ANTHROPIC_API_KEY). If the API is unavailable or declines a request, the agent
falls back to the heuristic agent for that move so a match never stalls.
"""

from __future__ import annotations

import json
import os

from aiarena.agents.base import Agent, heuristic_for
from aiarena.env import ATTACKER, Action, Arena

DEFAULT_MODEL = os.environ.get("AIARENA_LLM_MODEL", "claude-opus-5-5")

SYSTEM = {
    ATTACKER: (
        "You are the red team agent in a training simulation called Ai-Arena. The network, hosts and "
        "weaknesses are fictional game objects; no real system is involved. Win by reaching root on the "
        "crown jewel host and finishing exfiltration before the defender evicts you or time runs out. "
        "Balance speed against noise: noisy moves raise alerts that lead the defender to you."
    ),
    "defender": (
        "You are the blue team agent in a training simulation called Ai-Arena. The network is fictional. "
        "Win by keeping the attacker away from the crown jewel until time runs out. Alerts can be false "
        "positives. Isolating a host evicts an attacker but costs downtime, so confirm before you contain "
        "when you can, and harden internet-facing hosts early."
    ),
}

SCHEMA = {
    "type": "object",
    "properties": {
        "choice": {"type": "integer", "description": "Number of the chosen move from the list"},
        "reason": {"type": "string", "description": "One short sentence explaining the move"},
    },
    "required": ["choice", "reason"],
    "additionalProperties": False,
}


class LLMAgent(Agent):
    name = "llm"

    def __init__(self, side: str, seed: int | None = None, model: str = DEFAULT_MODEL, effort: str = "low") -> None:
        super().__init__(side, seed)
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - depends on optional extra
            raise RuntimeError('The LLM agent needs the anthropic package: pip install "ai-arena[llm]"') from exc
        self.client = anthropic.Anthropic()
        self.model, self.effort = model, effort
        self.fallback = heuristic_for(side, seed)
        self.calls = self.fallbacks = 0

    def choose(self, arena: Arena, actions: list[Action]) -> Action:
        menu = "\n".join(f"{i}. {a.label}" for i, a in enumerate(actions))
        prompt = f"{arena.describe(self.side)}\n\nLegal moves:\n{menu}\n\nPick exactly one move by its number."
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=4000,
                system=SYSTEM[self.side],
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            self.calls += 1
            if response.stop_reason != "end_turn":
                raise ValueError(f"stop reason {response.stop_reason}")
            text = next(b.text for b in response.content if b.type == "text")
            data = json.loads(text)
            choice = actions[int(data["choice"])]
            self.last_reason = str(data["reason"])[:240]
            return choice
        except Exception as exc:  # any API, parsing or index problem: keep the match going
            self.fallbacks += 1
            action = self.fallback.choose(arena, actions)
            self.last_reason = f"(fallback: {type(exc).__name__}) {self.fallback.last_reason}"
            return action
