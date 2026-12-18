# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""Agent interface and the two baseline agents."""

from __future__ import annotations

import random

from aiarena.env import ATTACKER, ROOT, USER, Action, Arena


class Agent:
    name = "agent"

    def __init__(self, side: str, seed: int | None = None) -> None:
        self.side = side
        self.rng = random.Random(seed)
        self.last_reason = ""

    def start(self, arena: Arena) -> None:
        """Called once before a match."""

    def choose(self, arena: Arena, actions: list[Action]) -> Action:
        raise NotImplementedError

    def learn(self, arena: Arena, reward: float) -> None:
        """Called after every tick with the reward for this side."""

    def finish(self, arena: Arena, reward: float) -> None:
        """Called once when the match ends."""


class RandomAgent(Agent):
    """Picks any legal move. The floor every other agent should beat."""

    name = "random"

    def choose(self, arena: Arena, actions: list[Action]) -> Action:
        self.last_reason = "random move"
        return self.rng.choice(actions)


class HeuristicAttacker(Agent):
    """Rule-based attacker that follows a classic kill chain: in, up, across, out."""

    name = "heuristic"

    def score(self, arena: Arena, a: Action) -> float:
        host = arena.hosts.get(a.target) if a.target else None
        if a.kind == "exfiltrate":
            return 100
        if a.kind == "dump_creds":
            return 80
        if a.kind == "lateral":
            return 70 + (20 if host.crown else 0) + host.value / 10
        if a.kind == "escalate":
            return 58
        if a.kind == "exploit":
            vuln = arena.scenario.vulns[a.vuln]
            return 40 + vuln.chance * 30 + (15 if host.crown else 0) + (8 if vuln.grants == ROOT else 0) - vuln.noise * 12
        if a.kind == "scan":
            return 30 + 8 * (host.zone != "dmz") + 10 * host.crown
        return 0

    def choose(self, arena: Arena, actions: list[Action]) -> Action:
        best = max(actions, key=lambda a: self.score(arena, a) + self.rng.random() * 6)
        self.last_reason = f"kill chain priority: {best.kind}"
        return best


class HeuristicDefender(Agent):
    """Rule-based SOC analyst: contain what is confirmed, chase strong signals, harden the rest."""

    name = "heuristic"

    def choose(self, arena: Arena, actions: list[Action]) -> Action:
        legal = set(actions)

        def pick(action: Action, reason: str) -> Action:
            self.last_reason = reason
            return action

        confirmed = sorted((h for h in arena.confirmed if h not in arena.isolated), key=lambda h: -arena.hosts[h].value)
        if confirmed:
            return pick(Action(self.side, "isolate", confirmed[0]), f"{confirmed[0]} is confirmed compromised")

        rotate = Action(self.side, "rotate_creds")
        if arena.rotate_needed and rotate in legal:
            return pick(rotate, "a root foothold held credentials")

        for host, since in sorted(arena.isolated.items()):
            for vuln in arena.patchable_vulns(host):
                return pick(Action(self.side, "patch", host, vuln), f"patching {host} while it is offline")
            if arena.tick - since >= 2:
                return pick(Action(self.side, "restore", host), f"{host} is patched and clean")

        suspects = [h for h in arena.hosts if h not in arena.isolated and arena.suspicion[h] >= 0.9
                    and arena.tick - arena.cleared_at.get(h, -99) > 2]
        if suspects:
            host = max(suspects, key=lambda h: arena.suspicion[h] + arena.hosts[h].value / 100)
            return pick(Action(self.side, "investigate", host), f"suspicion on {host} is {arena.suspicion[host]:.1f}")

        for host in sorted(arena.hosts, key=lambda h: -arena.hosts[h].value):
            if arena.hosts[host].crown:
                mon = Action(self.side, "monitor", host)
                if mon in legal:
                    return pick(mon, f"watching the crown jewel {host}")

        patches = [a for a in actions if a.kind == "patch"]
        if patches:
            def risk(a: Action) -> float:
                h = arena.hosts[a.target]
                v = arena.scenario.vulns[a.vuln]
                return v.chance * (h.value + (25 if h.entry else 0)) * (1.5 if v.grants == ROOT else 1)
            best = max(patches, key=risk)
            return pick(best, f"highest-risk weakness: {best.vuln} on {best.target}")

        monitors = [a for a in actions if a.kind == "monitor"]
        if monitors:
            best = max(monitors, key=lambda a: arena.hosts[a.target].value)
            return pick(best, "adding visibility")
        return pick(Action(self.side, "wait"), "nothing urgent")


def heuristic_for(side: str, seed: int | None = None) -> Agent:
    return HeuristicAttacker(side, seed) if side == ATTACKER else HeuristicDefender(side, seed)


__all__ = ["Agent", "RandomAgent", "HeuristicAttacker", "HeuristicDefender", "heuristic_for", "USER", "ROOT"]
