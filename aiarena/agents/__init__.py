# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""Agent registry: build any agent by name."""

from __future__ import annotations

from aiarena.agents.base import Agent, HeuristicAttacker, HeuristicDefender, RandomAgent, heuristic_for
from aiarena.agents.qlearning import QLearningAgent, model_path

AGENTS = {
    "random": "Random moves. The baseline every agent must beat.",
    "heuristic": "Hand-written expert rules (kill chain for red, SOC playbook for blue).",
    "q": "Reinforcement learning agent trained by self-play against the other agents.",
    "llm": "Claude reasons over the battlefield and explains every move (needs API access).",
}


_Q_CACHE: dict[str, tuple[float, QLearningAgent]] = {}


def make_agent(name: str, side: str, seed: int | None = None) -> Agent:
    if name == "random":
        return RandomAgent(side, seed)
    if name == "heuristic":
        return heuristic_for(side, seed)
    if name == "q":
        path = model_path(side)
        if not path.exists():
            raise FileNotFoundError(f"No trained {side} model at {path}. Run: ai-arena train")
        stamp = path.stat().st_mtime
        cached = _Q_CACHE.get(side)
        if not cached or cached[0] != stamp:
            cached = _Q_CACHE[side] = (stamp, QLearningAgent.load(path, side))
        agent = QLearningAgent(side, seed, epsilon=0.0)
        agent.q, agent.episodes = cached[1].q, cached[1].episodes
        return agent
    if name == "llm":
        from aiarena.agents.llm import LLMAgent

        return LLMAgent(side, seed)
    raise ValueError(f"Unknown agent '{name}'. Choose from: {', '.join(AGENTS)}")


__all__ = ["AGENTS", "Agent", "HeuristicAttacker", "HeuristicDefender", "QLearningAgent", "RandomAgent", "make_agent"]
