# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""Command line: battle, train, tournament, serve, scenarios."""

from __future__ import annotations

import argparse
import json
import os
import sys

from aiarena import __version__
from aiarena.agents import AGENTS, make_agent
from aiarena.env import ATTACKER, DEFENDER, Scenario, list_scenarios
from aiarena.match import play

_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
RED, BLUE, YELLOW, DIM, BOLD, RESET = (
    ("\033[92m", "\033[36m", "\033[93m", "\033[2m", "\033[1m", "\033[0m") if _COLOR else ("",) * 6
)


def _battle(args: argparse.Namespace) -> int:
    red = make_agent(args.attacker, ATTACKER, args.seed)
    blue = make_agent(args.defender, DEFENDER, None if args.seed is None else args.seed + 1)
    result = play(args.scenario, red, blue, seed=args.seed)
    if args.json:
        print(json.dumps(result.to_dict(frames=not args.summary), indent=1))
        return 0
    sc = Scenario.load(args.scenario)
    print(f"{BOLD}Ai-Arena{RESET}  {sc.title}: {RED}{args.attacker}{RESET} attacker vs {BLUE}{args.defender}{RESET} defender\n")
    for frame in result.frames[1:]:
        tick = f"{DIM}[{frame['tick']:>2}]{RESET}"
        a = frame["attacker"]
        mark = f" {YELLOW}! alert{RESET}" if a["alerted"] else ""
        tech = f" {DIM}{a['technique']}{RESET}" if a["technique"] else ""
        print(f"{tick} {RED}ATK{RESET} {a['text']}{tech}{mark}")
        if frame["defender"]:
            print(f"     {BLUE}DEF{RESET} {frame['defender']['text']}  {DIM}({frame['defender']['reason']}){RESET}")
    color = RED if result.winner == ATTACKER else BLUE
    print(f"\n{BOLD}{color}{result.winner.upper()} WINS{RESET} after {result.ticks} ticks: {result.reason}")
    print(f"Score  attacker {result.attacker_score}  defender {result.defender_score}")
    return 0


def _train(args: argparse.Namespace) -> int:
    from aiarena.training import train

    def show(point: dict) -> None:
        print(f"episode {point['episode']:>6}  red beats expert defender {point['red_vs_heuristic']:6.1%}  "
              f"blue stops expert attacker {point['blue_vs_heuristic']:6.1%}", flush=True)

    summary = train(episodes=args.episodes, seed=args.seed, eval_every=args.eval_every, progress=show)
    print(f"\nTrained on {', '.join(summary['scenarios'])} in {summary['seconds']}s. "
          f"Expert vs expert baseline: red wins {summary['heuristic_baseline']['red']:.1%}.")
    print("Saved aiarena/models/attacker.json, defender.json and training_curve.json")
    return 0


def _tournament(args: argparse.Namespace) -> int:
    from aiarena.tournament import run_tournament

    result = run_tournament(args.agents, games=args.games, seed=args.seed)
    print(f"{'Agent':<12}{'Side':<10}{'Elo':>6}{'Win rate':>10}{'Games':>8}")
    for row in result["leaderboard"]:
        print(f"{row['agent']:<12}{row['side']:<10}{row['elo']:>6}{row['win_rate']:>10.1%}{row['games']:>8}")
    if args.save:
        from aiarena.api import LEADERBOARD_FILE

        LEADERBOARD_FILE.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"\nSaved {LEADERBOARD_FILE.name}")
    return 0


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    print(f"Ai-Arena dashboard on http://{args.host}:{args.port}")
    uvicorn.run("aiarena.api:app", host=args.host, port=args.port, log_level="warning")
    return 0


def _scenarios(_: argparse.Namespace) -> int:
    for name in list_scenarios():
        sc = Scenario.load(name)
        print(f"{name:<10} {len(sc.hosts)} hosts, {sc.max_ticks} ticks. {sc.description}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ai-arena", description="Attacker and defender AI agents battling on a simulated network.")
    parser.add_argument("--version", action="version", version=f"ai-arena {__version__}, (c) 2026 Riyadh Alotaibi, MIT License")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("battle", help="Run one match and narrate it")
    p.add_argument("--scenario", default="corporate", choices=list_scenarios())
    p.add_argument("--attacker", default="heuristic", choices=list(AGENTS))
    p.add_argument("--defender", default="heuristic", choices=list(AGENTS))
    p.add_argument("--seed", type=int)
    p.add_argument("--json", action="store_true", help="Print the full match record as JSON")
    p.add_argument("--summary", action="store_true", help="With --json, leave out the frames")
    p.set_defaults(func=_battle)

    p = sub.add_parser("train", help="Train the reinforcement learning agents by self-play")
    p.add_argument("--episodes", type=int, default=30_000)
    p.add_argument("--eval-every", type=int, default=1_500)
    p.add_argument("--seed", type=int, default=7)
    p.set_defaults(func=_train)

    p = sub.add_parser("tournament", help="Round-robin tournament with Elo ratings")
    p.add_argument("--agents", nargs="+", default=["random", "heuristic", "q"], choices=list(AGENTS))
    p.add_argument("--games", type=int, default=40, help="Games per pairing per scenario")
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--save", action="store_true", help="Save the leaderboard for the dashboard")
    p.set_defaults(func=_tournament)

    p = sub.add_parser("serve", help="Start the live battle dashboard")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=_serve)

    p = sub.add_parser("scenarios", help="List the built-in networks")
    p.set_defaults(func=_scenarios)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
