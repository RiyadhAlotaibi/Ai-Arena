# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""Self-play training: the red and blue learners train together and learn from each other.

Each episode picks a random scenario and pairs each learner with an opponent drawn from a
pool (the other learner, the expert heuristic, or random play), so neither side overfits
to a single opponent. Every `eval_every` episodes both learners play greedy matches
against the heuristic agents and the win rates are written to a learning curve.
"""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable
from pathlib import Path

from aiarena.agents.base import RandomAgent, heuristic_for
from aiarena.agents.qlearning import MODEL_DIR, QLearningAgent
from aiarena.env import ATTACKER, DEFENDER, Scenario, list_scenarios
from aiarena.match import play

CURVE_FILE = MODEL_DIR / "training_curve.json"


class _Frozen:
    """Lets a learner act as an opponent without updating its table."""

    def __init__(self, agent: QLearningAgent) -> None:
        self.agent = agent
        self.name = agent.name
        self.last_reason = ""

    def start(self, arena) -> None: ...
    def learn(self, arena, reward) -> None: ...
    def finish(self, arena, reward) -> None: ...

    def choose(self, arena, actions):
        saved, self.agent.epsilon = self.agent.epsilon, 0.0
        state, action = self.agent._state, self.agent._action
        try:
            return self.agent.choose(arena, actions)
        finally:
            self.agent.epsilon = saved
            self.agent._state, self.agent._action = state, action


def evaluate(red: QLearningAgent, blue: QLearningAgent, scenarios: list[Scenario], games: int, seed: int) -> dict:
    """Greedy win rates of each learner against the expert heuristic."""
    red_wins = blue_wins = 0
    for i in range(games):
        sc = scenarios[i % len(scenarios)]
        r = play(sc, _Frozen(red), heuristic_for(DEFENDER, seed + i), seed=seed + i, record=False)
        red_wins += r.winner == ATTACKER
        b = play(sc, heuristic_for(ATTACKER, seed + i), _Frozen(blue), seed=seed + 50_000 + i, record=False)
        blue_wins += b.winner == DEFENDER
    return {"red_vs_heuristic": red_wins / games, "blue_vs_heuristic": blue_wins / games}


def train(episodes: int = 20_000, seed: int = 7, eval_every: int = 1_000, eval_games: int = 120,
          scenario_names: list[str] | None = None, out_dir: Path = MODEL_DIR,
          progress: Callable[[dict], None] | None = None) -> dict:
    rng = random.Random(seed)
    scenarios = [Scenario.load(n) for n in (scenario_names or list_scenarios())]
    red = QLearningAgent(ATTACKER, seed, epsilon=0.25)
    blue = QLearningAgent(DEFENDER, seed + 1, epsilon=0.25)
    baseline = {"red": 0.0, "blue": 0.0}
    for i in range(eval_games):
        sc = scenarios[i % len(scenarios)]
        baseline["red"] += play(sc, heuristic_for(ATTACKER, i), heuristic_for(DEFENDER, i), seed=900_000 + i, record=False).winner == ATTACKER
    baseline["red"] /= eval_games
    baseline["blue"] = 1 - baseline["red"]

    curve = [{"episode": 0, **evaluate(red, blue, scenarios, eval_games, 1_000_000)}]
    if progress:
        progress(curve[-1])
    started = time.time()

    for ep in range(1, episodes + 1):
        # exploration decays from 0.25 to 0.03 over the run
        eps = max(0.03, 0.25 * (1 - ep / (episodes * 0.8)))
        red.epsilon = blue.epsilon = eps
        sc = rng.choice(scenarios)
        roll = rng.random()
        if roll < 0.45:      # learner vs learner: both update
            play(sc, red, blue, seed=rng.randrange(1 << 30), record=False)
        elif roll < 0.85:    # each learner vs the expert
            play(sc, red, heuristic_for(DEFENDER, ep), seed=rng.randrange(1 << 30), record=False)
            play(sc, heuristic_for(ATTACKER, ep), blue, seed=rng.randrange(1 << 30), record=False)
        else:                # random opponents keep the table from going blind to odd play
            play(sc, red, RandomAgent(DEFENDER, ep), seed=rng.randrange(1 << 30), record=False)
            play(sc, RandomAgent(ATTACKER, ep), blue, seed=rng.randrange(1 << 30), record=False)

        if ep % eval_every == 0:
            point = {"episode": ep, **evaluate(red, blue, scenarios, eval_games, 1_000_000)}
            curve.append(point)
            if progress:
                progress(point)

    red.epsilon = blue.epsilon = 0.0
    red.save(out_dir / "attacker.json")
    blue.save(out_dir / "defender.json")
    summary = {
        "episodes": episodes,
        "seconds": round(time.time() - started, 1),
        "scenarios": [s.name for s in scenarios],
        "heuristic_baseline": baseline,
        "curve": curve,
        "states": {"attacker": len(red.q), "defender": len(blue.q)},
    }
    (out_dir / "training_curve.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary
