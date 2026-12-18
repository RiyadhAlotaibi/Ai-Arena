# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

from aiarena.agents import make_agent
from aiarena.agents.qlearning import QLearningAgent
from aiarena.env import ATTACKER, DEFENDER, list_scenarios
from aiarena.match import play
from aiarena.tournament import run_tournament
from aiarena.training import train


def win_rate(red: str, blue: str, games: int = 60) -> float:
    wins = 0
    for i in range(games):
        sc = list_scenarios()[i % 3]
        r = play(sc, make_agent(red, ATTACKER, i), make_agent(blue, DEFENDER, i + 1), seed=10_000 + i, record=False)
        wins += r.winner == ATTACKER
    return wins / games


def test_heuristic_defender_beats_random_attacker():
    assert win_rate("random", "heuristic") < 0.15


def test_heuristic_attacker_beats_random_defender():
    assert win_rate("heuristic", "random") > 0.8


def test_trained_models_match_the_experts():
    assert win_rate("heuristic", "q", 90) < win_rate("heuristic", "heuristic", 90)
    assert win_rate("q", "heuristic", 90) >= win_rate("heuristic", "heuristic", 90)


def test_frames_record_every_tick():
    result = play("cloud", make_agent("q", ATTACKER, 1), make_agent("q", DEFENDER, 2), seed=5)
    assert len(result.frames) == result.ticks + 1
    assert result.frames[-1]["state"]["tick"] == result.ticks
    assert all(f["attacker"]["reason"] for f in result.frames[1:])


def test_short_training_improves_and_saves(tmp_path):
    summary = train(episodes=600, eval_every=300, eval_games=30, out_dir=tmp_path)
    assert (tmp_path / "attacker.json").exists() and (tmp_path / "defender.json").exists()
    first, last = summary["curve"][0], summary["curve"][-1]
    assert last["blue_vs_heuristic"] > first["blue_vs_heuristic"]
    loaded = QLearningAgent.load(tmp_path / "defender.json", DEFENDER)
    assert loaded.q


def test_tournament_elo_orders_agents():
    result = run_tournament(["random", "heuristic"], games=6)
    ranks = {(r["agent"], r["side"]): r["elo"] for r in result["leaderboard"]}
    assert ranks[("heuristic", DEFENDER)] > ranks[("random", DEFENDER)]
