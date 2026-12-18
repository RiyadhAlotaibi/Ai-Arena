# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""Runs one match between an attacker and a defender and records every frame."""

from __future__ import annotations

from dataclasses import dataclass, field

from aiarena.agents.base import Agent
from aiarena.env import ATTACKER, DEFENDER, Arena, Scenario

WIN_BONUS = 100.0
TICK_COST = 0.5
EVICTION_BONUS = 15.0


@dataclass
class MatchResult:
    scenario: str
    attacker: str
    defender: str
    seed: int | None
    winner: str
    reason: str
    ticks: int
    attacker_score: float
    defender_score: float
    frames: list[dict] = field(default_factory=list)

    def to_dict(self, frames: bool = True) -> dict:
        data = {k: v for k, v in self.__dict__.items() if k != "frames"}
        if frames:
            data["frames"] = self.frames
        return data


def play(scenario: Scenario | str, attacker: Agent, defender: Agent, seed: int | None = None,
         record: bool = True) -> MatchResult:
    if isinstance(scenario, str):
        scenario = Scenario.load(scenario)
    arena = Arena(scenario, seed)
    attacker.start(arena)
    defender.start(arena)
    frames: list[dict] = []
    if record:
        frames.append({"tick": 0, "attacker": None, "defender": None, "alerts": [], "state": arena.snapshot()})

    while not arena.done:
        before_damage, before_exfil = arena.damage, arena.exfil
        before_downtime, before_evictions = arena.downtime, arena.evictions
        tick = arena.tick

        red_action = attacker.choose(arena, arena.legal_actions(ATTACKER))
        red = arena.apply(red_action)
        blue = None
        if not arena.done:
            blue_action = defender.choose(arena, arena.legal_actions(DEFENDER))
            blue = arena.apply(blue_action)
        arena.end_tick()

        gained = (arena.damage - before_damage) + (arena.exfil - before_exfil) * 100
        red_reward = gained - TICK_COST
        blue_reward = -gained - (arena.downtime - before_downtime) + EVICTION_BONUS * (arena.evictions - before_evictions)
        if arena.done:
            red_win = arena.winner == ATTACKER
            attacker.finish(arena, red_reward + (WIN_BONUS if red_win else -WIN_BONUS / 2))
            defender.finish(arena, blue_reward + (-WIN_BONUS if red_win else WIN_BONUS))
        else:
            attacker.learn(arena, red_reward)
            defender.learn(arena, blue_reward)

        if record:
            red_event = red.to_dict() | {"reason": attacker.last_reason}
            blue_event = blue.to_dict() | {"reason": defender.last_reason} if blue else None
            frames.append({
                "tick": tick + 1,
                "attacker": red_event,
                "defender": blue_event,
                "alerts": arena.alerts_since(tick),
                "state": arena.snapshot(),
            })

    return MatchResult(
        scenario=scenario.name, attacker=attacker.name, defender=defender.name, seed=seed,
        winner=arena.winner, reason=arena.reason, ticks=arena.tick,
        attacker_score=arena.attacker_score, defender_score=arena.defender_score, frames=frames,
    )
