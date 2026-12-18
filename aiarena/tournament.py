# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""Round-robin tournament with Elo ratings for every attacker and defender agent."""

from __future__ import annotations

import zlib
from collections import defaultdict
from dataclasses import dataclass

from aiarena.agents import make_agent
from aiarena.env import ATTACKER, DEFENDER, Scenario, list_scenarios
from aiarena.match import play

K_FACTOR = 16
START_ELO = 1000.0


@dataclass
class Standing:
    agent: str
    side: str
    elo: float = START_ELO
    games: int = 0
    wins: int = 0

    @property
    def win_rate(self) -> float:
        return self.wins / self.games if self.games else 0.0

    def to_dict(self) -> dict:
        return {"agent": self.agent, "side": self.side, "elo": round(self.elo), "games": self.games,
                "wins": self.wins, "win_rate": round(self.win_rate, 3)}


def _expected(a: float, b: float) -> float:
    return 1 / (1 + 10 ** ((b - a) / 400))


def run_tournament(agents: list[str] | None = None, games: int = 30, scenarios: list[str] | None = None,
                   seed: int = 2026) -> dict:
    """Every attacker plays every defender `games` times on each scenario."""
    agents = agents or ["random", "heuristic", "q"]
    scenario_objs = [Scenario.load(n) for n in (scenarios or list_scenarios())]
    table = {(a, side): Standing(a, side) for a in agents for side in (ATTACKER, DEFENDER)}
    matrix: dict[str, dict[str, dict]] = defaultdict(dict)

    # interleave pairings so Elo does not depend on the order of the agent list
    rounds = [(r, b, sc, g) for g in range(games) for sc in scenario_objs for r in agents for b in agents]
    for red_name, blue_name, sc, g in rounds:
        match_seed = seed + g * 1009 + zlib.crc32(f"{red_name}|{blue_name}|{sc.name}".encode()) % 997
        result = play(sc, make_agent(red_name, ATTACKER, match_seed), make_agent(blue_name, DEFENDER, match_seed + 1),
                      seed=match_seed, record=False)
        red, blue = table[(red_name, ATTACKER)], table[(blue_name, DEFENDER)]
        red_won = 1.0 if result.winner == ATTACKER else 0.0
        exp = _expected(red.elo, blue.elo)
        red.elo += K_FACTOR * (red_won - exp)
        blue.elo += K_FACTOR * ((1 - red_won) - (1 - exp))
        red.games += 1
        blue.games += 1
        red.wins += int(red_won)
        blue.wins += int(not red_won)
        cell = matrix[red_name].setdefault(blue_name, {"games": 0, "attacker_wins": 0})
        cell["games"] += 1
        cell["attacker_wins"] += int(red_won)

    leaderboard = sorted((s.to_dict() for s in table.values()), key=lambda s: -s["elo"])
    for row in matrix.values():
        for cell in row.values():
            cell["attacker_win_rate"] = round(cell["attacker_wins"] / cell["games"], 3)
    return {
        "games_per_pairing": games * len(scenario_objs),
        "scenarios": [s.name for s in scenario_objs],
        "leaderboard": leaderboard,
        "matrix": matrix,
    }
