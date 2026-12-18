# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

import pytest

from aiarena.env import ATTACKER, DEFENDER, ROOT, USER, Action, Arena, Scenario, list_scenarios


@pytest.fixture()
def arena():
    return Arena(Scenario.load("corporate"), seed=1)


def test_scenarios_are_consistent():
    for name in list_scenarios():
        sc = Scenario.load(name)
        names = {h.name for h in sc.hosts}
        assert sum(h.crown for h in sc.hosts) == 1
        assert any(h.entry for h in sc.hosts)
        for h in sc.hosts:
            assert set(h.links) <= names and set(h.creds_for) <= names
            assert set(h.vulns) <= set(sc.vulns)


def test_attacker_starts_outside(arena):
    acts = arena.legal_actions(ATTACKER)
    assert {a.kind for a in acts} == {"scan", "wait"}
    assert {a.target for a in acts if a.target} == {"web01", "mail01", "vpn01"}


def test_illegal_action_rejected(arena):
    with pytest.raises(ValueError):
        arena.apply(Action(ATTACKER, "exploit", "db01", "db_default"))


def test_exploit_and_lateral_flow(arena):
    arena.footholds["app01"] = ROOT
    arena.discovered.add("app01")
    acts = arena.legal_actions(ATTACKER)
    assert Action(ATTACKER, "dump_creds", "app01") in acts
    arena.rng.random = lambda: 0.0  # every roll succeeds
    arena.apply(Action(ATTACKER, "dump_creds", "app01"))
    assert "db01" in arena.creds
    arena.apply(Action(ATTACKER, "lateral", "db01"))
    assert arena.footholds["db01"] == USER


def test_isolation_evicts_and_costs_downtime(arena):
    arena.footholds["web01"] = USER
    arena.apply(Action(DEFENDER, "isolate", "web01"))
    assert "web01" not in arena.footholds and arena.evictions == 1
    arena.end_tick()
    assert arena.downtime > 0


def test_exfiltration_wins(arena):
    arena.footholds["db01"] = ROOT
    for _ in range(4):
        arena.apply(Action(ATTACKER, "exfiltrate", "db01"))
    assert arena.winner == ATTACKER


def test_human_weaknesses_cannot_be_patched(arena):
    patches = {(a.target, a.vuln) for a in arena.legal_actions(DEFENDER) if a.kind == "patch"}
    assert ("mail01", "phishing") not in patches and ("web01", "sqli") in patches
    for host in ("web01", "vpn01"):
        for vuln in arena.patchable_vulns(host):
            arena.patched.add((host, vuln))
    arena.end_tick()
    assert arena.winner is None  # phishing keeps a way in open


def test_same_seed_same_match():
    from aiarena.agents import make_agent
    from aiarena.match import play

    runs = [play("startup", make_agent("heuristic", ATTACKER, 3), make_agent("heuristic", DEFENDER, 4), seed=3)
            for _ in range(2)]
    assert runs[0].to_dict() == runs[1].to_dict()
