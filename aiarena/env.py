# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""The battlefield: a simulated network that both agents act on, one move each per tick.

Nothing here touches a real system. Hosts, weaknesses and attacks are abstract objects
with probabilities, so the arena can run thousands of matches per minute for training.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

SCENARIO_DIR = Path(__file__).parent / "scenarios"

ATTACKER = "attacker"
DEFENDER = "defender"
NONE, USER, ROOT = 0, 1, 2
ZONE_ORDER = {"dmz": 0, "internal": 1, "crown": 2}

# Generic attacker moves and the MITRE ATT&CK technique each one represents.
ATTACK_MOVES = {
    "scan": ("T1046", "Network service discovery", 0.3),
    "escalate": ("T1068", "Exploitation for privilege escalation", 0.45),
    "dump_creds": ("T1003", "OS credential dumping", 0.5),
    "lateral": ("T1021", "Remote services with stolen credentials", 0.25),
    "exfiltrate": ("T1041", "Exfiltration over C2 channel", 0.6),
}
ESCALATE_CHANCE = 0.4
DUMP_CHANCE = 0.8
LATERAL_CHANCE = 0.85
EXFIL_STEP = 0.25
FALSE_POSITIVE_RATE = 0.25
MONITOR_BOOST = 1.7
MAX_MONITORED = 3
ROTATE_COOLDOWN = 6
DOWNTIME_RATE = 0.12
OUTAGE_BUDGET = 60.0

FALSE_POSITIVES = [
    "Login from a new device",
    "Unusual outbound DNS volume",
    "Scheduled task created by an admin",
    "Antivirus signature update failed",
    "Large file copied to a USB drive",
]


@dataclass(frozen=True)
class Vuln:
    id: str
    name: str
    technique: str
    chance: float
    grants: int
    noise: float
    patchable: bool = True


@dataclass(frozen=True)
class Host:
    name: str
    zone: str
    os: str
    value: int
    vulns: tuple[str, ...]
    links: tuple[str, ...]
    creds_for: tuple[str, ...]
    entry: bool = False
    crown: bool = False


@dataclass(frozen=True)
class Scenario:
    name: str
    title: str
    description: str
    max_ticks: int
    vulns: dict[str, Vuln]
    hosts: tuple[Host, ...]

    @classmethod
    def load(cls, name_or_path: str | Path) -> "Scenario":
        path = Path(name_or_path)
        if not path.suffix:
            path = SCENARIO_DIR / f"{name_or_path}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        vulns = {
            key: Vuln(key, v["name"], v["technique"], v["chance"], ROOT if v["grants"] == "root" else USER, v["noise"],
                      v.get("patchable", True))
            for key, v in data["vulns"].items()
        }
        hosts = tuple(
            Host(
                name=h["name"], zone=h["zone"], os=h["os"], value=h["value"],
                vulns=tuple(h["vulns"]), links=tuple(h["links"]), creds_for=tuple(h["creds_for"]),
                entry=h.get("entry", False), crown=h.get("crown", False),
            )
            for h in data["hosts"]
        )
        return cls(data["name"], data["title"], data["description"], data["max_ticks"], vulns, hosts)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "max_ticks": self.max_ticks,
            "hosts": [
                {"name": h.name, "zone": h.zone, "os": h.os, "value": h.value, "entry": h.entry,
                 "crown": h.crown, "links": list(h.links),
                 "vulns": [{"id": v, "name": self.vulns[v].name, "technique": self.vulns[v].technique,
                            "patchable": self.vulns[v].patchable} for v in h.vulns]}
                for h in self.hosts
            ],
        }


def list_scenarios() -> list[str]:
    return sorted(p.stem for p in SCENARIO_DIR.glob("*.json"))


@dataclass(frozen=True)
class Action:
    side: str
    kind: str
    target: str | None = None
    vuln: str | None = None

    @property
    def label(self) -> str:
        parts = [self.kind]
        if self.target:
            parts.append(self.target)
        if self.vuln:
            parts.append(self.vuln)
        return " ".join(parts)


@dataclass
class Outcome:
    action: Action
    success: bool
    text: str
    technique: str | None = None
    alerted: bool = False

    def to_dict(self) -> dict:
        return {
            "side": self.action.side, "kind": self.action.kind, "target": self.action.target,
            "vuln": self.action.vuln, "success": self.success, "text": self.text,
            "technique": self.technique, "alerted": self.alerted,
        }


@dataclass
class Arena:
    scenario: Scenario
    seed: int | None = None
    rng: random.Random = field(init=False)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.hosts = {h.name: h for h in self.scenario.hosts}
        self.adjacent: dict[str, set[str]] = {name: set() for name in self.hosts}
        for host in self.scenario.hosts:
            for other in host.links:
                self.adjacent[host.name].add(other)
                self.adjacent[other].add(host.name)
        self.crown = next(h.name for h in self.scenario.hosts if h.crown)
        self.reset()

    # ------------------------------------------------------------------ state
    def reset(self) -> None:
        self.tick = 0
        self.winner: str | None = None
        self.reason = ""
        # attacker side
        self.footholds: dict[str, int] = {}
        self.discovered: set[str] = set()
        self.creds: set[str] = set()
        self.exfil = 0.0
        self.owned_ever: dict[str, int] = {}
        # defender side
        self.isolated: dict[str, int] = {}
        self.patched: set[tuple[str, str]] = set()
        self.monitored: set[str] = set()
        self.suspicion: dict[str, float] = {name: 0.0 for name in self.hosts}
        self.confirmed: set[str] = set()
        self.cleared_at: dict[str, int] = {}
        self.last_rotate = -ROTATE_COOLDOWN
        self.rotate_needed = False
        self.evictions = 0
        self.downtime = 0.0
        self.alerts: list[dict] = []

    @property
    def damage(self) -> float:
        return sum(self.hosts[h].value * (1.0 if p == ROOT else 0.5) for h, p in self.owned_ever.items())

    @property
    def attacker_score(self) -> float:
        return round(self.damage + self.exfil * 100, 1)

    @property
    def defender_score(self) -> float:
        return round(max(0.0, 200 - self.attacker_score - self.downtime), 1)

    @property
    def done(self) -> bool:
        return self.winner is not None

    # ------------------------------------------------------------ visibility
    def reachable(self) -> set[str]:
        """Hosts the attacker can touch: internet-facing ones plus neighbours of footholds."""
        reach = {h.name for h in self.scenario.hosts if h.entry}
        for host in self.footholds:
            reach |= self.adjacent[host]
        return {h for h in reach if h not in self.isolated}

    def open_vulns(self, host: str) -> list[str]:
        return [v for v in self.hosts[host].vulns if (host, v) not in self.patched]

    def patchable_vulns(self, host: str) -> list[str]:
        return [v for v in self.open_vulns(host) if self.scenario.vulns[v].patchable]

    def legal_actions(self, side: str) -> list[Action]:
        return self._attacker_actions() if side == ATTACKER else self._defender_actions()

    def _attacker_actions(self) -> list[Action]:
        acts: list[Action] = []
        reach = self.reachable()
        for host in sorted(reach):
            if host not in self.discovered:
                acts.append(Action(ATTACKER, "scan", host))
            elif self.footholds.get(host, NONE) < ROOT:
                for vuln in self.open_vulns(host):
                    if self.scenario.vulns[vuln].grants > self.footholds.get(host, NONE):
                        acts.append(Action(ATTACKER, "exploit", host, vuln))
            if host in self.creds and host not in self.footholds:
                acts.append(Action(ATTACKER, "lateral", host))
        for host, priv in sorted(self.footholds.items()):
            if priv == USER:
                acts.append(Action(ATTACKER, "escalate", host))
            elif set(self.hosts[host].creds_for) - self.creds:
                acts.append(Action(ATTACKER, "dump_creds", host))
            if priv == ROOT and self.hosts[host].crown:
                acts.append(Action(ATTACKER, "exfiltrate", host))
        acts.append(Action(ATTACKER, "wait"))
        return acts

    def _defender_actions(self) -> list[Action]:
        acts: list[Action] = []
        for name in sorted(self.hosts):
            if name in self.isolated:
                acts.append(Action(DEFENDER, "restore", name))
            else:
                acts.append(Action(DEFENDER, "investigate", name))
                acts.append(Action(DEFENDER, "isolate", name))
                if name not in self.monitored and len(self.monitored) < MAX_MONITORED:
                    acts.append(Action(DEFENDER, "monitor", name))
            for vuln in self.patchable_vulns(name):
                acts.append(Action(DEFENDER, "patch", name, vuln))
        if self.tick - self.last_rotate >= ROTATE_COOLDOWN:
            acts.append(Action(DEFENDER, "rotate_creds"))
        acts.append(Action(DEFENDER, "wait"))
        return acts

    # ---------------------------------------------------------------- moves
    def apply(self, action: Action) -> Outcome:
        if self.done:
            raise RuntimeError("match is over")
        if action not in self.legal_actions(action.side):
            raise ValueError(f"illegal action for {action.side}: {action.label}")
        handler = getattr(self, f"_do_{action.kind}")
        return handler(action)

    def _alert(self, host: str, technique: str | None, noise: float, text: str) -> bool:
        chance = min(0.95, noise * (MONITOR_BOOST if host in self.monitored else 1.0))
        if self.rng.random() >= chance:
            return False
        severity = "high" if noise >= 0.5 else "medium"
        self.alerts.append({"tick": self.tick, "host": host, "technique": technique, "severity": severity, "text": text, "real": True})
        self.suspicion[host] += 1.0 if severity == "high" else 0.6
        return True

    def _gain(self, host: str, priv: int) -> None:
        self.footholds[host] = max(self.footholds.get(host, NONE), priv)
        self.owned_ever[host] = max(self.owned_ever.get(host, NONE), self.footholds[host])

    def _do_wait(self, action: Action) -> Outcome:
        return Outcome(action, True, f"{action.side.title()} waits")

    def _do_scan(self, action: Action) -> Outcome:
        technique, _, noise = ATTACK_MOVES["scan"]
        self.discovered.add(action.target)
        found = len(self.open_vulns(action.target))
        alerted = self._alert(action.target, technique, noise, "Port scan detected")
        return Outcome(action, True, f"Scanned {action.target}: {found} weakness(es) found", technique, alerted)

    def _do_exploit(self, action: Action) -> Outcome:
        vuln = self.scenario.vulns[action.vuln]
        success = self.rng.random() < vuln.chance
        if success:
            self._gain(action.target, vuln.grants)
        alerted = self._alert(action.target, vuln.technique, vuln.noise, f"Exploit attempt: {vuln.name}")
        level = "root" if vuln.grants == ROOT else "user"
        text = f"{vuln.name} on {action.target}: " + (f"{level} access gained" if success else "failed")
        return Outcome(action, success, text, vuln.technique, alerted)

    def _do_escalate(self, action: Action) -> Outcome:
        technique, name, noise = ATTACK_MOVES["escalate"]
        success = self.rng.random() < ESCALATE_CHANCE
        if success:
            self._gain(action.target, ROOT)
        alerted = self._alert(action.target, technique, noise, "Privilege escalation attempt")
        return Outcome(action, success, f"{name} on {action.target}: " + ("now root" if success else "failed"), technique, alerted)

    def _do_dump_creds(self, action: Action) -> Outcome:
        technique, name, noise = ATTACK_MOVES["dump_creds"]
        success = self.rng.random() < DUMP_CHANCE
        new = set(self.hosts[action.target].creds_for) - self.creds
        if success:
            self.creds |= new
        alerted = self._alert(action.target, technique, noise, "Credential dumping behaviour")
        text = f"{name} on {action.target}: " + (f"credentials for {', '.join(sorted(new))}" if success else "failed")
        return Outcome(action, success, text, technique, alerted)

    def _do_lateral(self, action: Action) -> Outcome:
        technique, name, noise = ATTACK_MOVES["lateral"]
        success = self.rng.random() < LATERAL_CHANCE
        if success:
            self._gain(action.target, USER)
            self.discovered.add(action.target)
        alerted = self._alert(action.target, technique, noise, "Logon with valid account from unusual host")
        return Outcome(action, success, f"Moved to {action.target} with stolen credentials" if success else f"Login to {action.target} failed", technique, alerted)

    def _do_exfiltrate(self, action: Action) -> Outcome:
        technique, name, noise = ATTACK_MOVES["exfiltrate"]
        self.exfil = min(1.0, self.exfil + EXFIL_STEP)
        alerted = self._alert(action.target, technique, noise, "Large outbound data transfer")
        if self.exfil >= 1.0:
            self.winner, self.reason = ATTACKER, f"Crown jewels stolen from {action.target}"
        return Outcome(action, True, f"Exfiltrating from {action.target}: {int(self.exfil * 100)}%", technique, alerted)

    def _do_investigate(self, action: Action) -> Outcome:
        host = action.target
        if host in self.footholds:
            accuracy = 0.97 if host in self.monitored else 0.85
            if self.rng.random() < accuracy:
                self.confirmed.add(host)
                self.suspicion[host] = 3.0
                return Outcome(action, True, f"Investigation of {host}: attacker activity confirmed")
            return Outcome(action, False, f"Investigation of {host}: nothing found")
        self.suspicion[host] = 0.0
        self.cleared_at[host] = self.tick
        return Outcome(action, True, f"Investigation of {host}: host is clean")

    def _do_isolate(self, action: Action) -> Outcome:
        host = action.target
        self.isolated[host] = self.tick
        evicted = self.footholds.pop(host, None)
        if evicted:
            self.evictions += 1
            if evicted == ROOT and self.hosts[host].creds_for:
                self.rotate_needed = True
        self.confirmed.discard(host)
        self.suspicion[host] = 0.0
        return Outcome(action, True, f"Isolated {host}" + (" and evicted the attacker" if evicted else ""))

    def _do_restore(self, action: Action) -> Outcome:
        self.isolated.pop(action.target)
        return Outcome(action, True, f"Rebuilt {action.target} from a clean image and brought it back online")

    def _do_patch(self, action: Action) -> Outcome:
        self.patched.add((action.target, action.vuln))
        return Outcome(action, True, f"Patched {self.scenario.vulns[action.vuln].name} on {action.target}")

    def _do_monitor(self, action: Action) -> Outcome:
        self.monitored.add(action.target)
        return Outcome(action, True, f"Deployed extra sensors on {action.target}")

    def _do_rotate_creds(self, action: Action) -> Outcome:
        stolen = len(self.creds)
        self.creds.clear()
        self.last_rotate = self.tick
        self.rotate_needed = False
        self.downtime += 2.0
        return Outcome(action, True, "Rotated all credentials" + (f", {stolen} stolen set(s) now useless" if stolen else ""))

    # ----------------------------------------------------------- end of tick
    def end_tick(self) -> None:
        if self.rng.random() < FALSE_POSITIVE_RATE:
            candidates = [h for h in self.hosts if h not in self.isolated]
            if candidates:
                host = self.rng.choice(candidates)
                self.alerts.append({"tick": self.tick, "host": host, "technique": None, "severity": "low",
                                    "text": self.rng.choice(FALSE_POSITIVES), "real": False})
                self.suspicion[host] += 0.4
        for host in self.suspicion:
            self.suspicion[host] = round(self.suspicion[host] * 0.85, 3)
        self.downtime += sum(self.hosts[h].value * DOWNTIME_RATE for h in self.isolated)
        self.tick += 1
        if self.winner:
            return
        if self.downtime >= OUTAGE_BUDGET:
            self.winner, self.reason = ATTACKER, "Business outage: the defender took too much of the network offline"
        elif self.tick >= self.scenario.max_ticks:
            self.winner, self.reason = DEFENDER, "Defender held the network until the end"
        elif not self.footholds and self._locked_out():
            self.winner, self.reason = DEFENDER, "Every way into the network is patched"

    def _locked_out(self) -> bool:
        """No foothold, no usable stolen credentials and every internet-facing weakness patched."""
        entries = [h.name for h in self.scenario.hosts if h.entry]
        return not any(self.open_vulns(h) for h in entries) and not (self.creds & set(entries))

    def alerts_since(self, tick: int) -> list[dict]:
        return [a for a in self.alerts if a["tick"] >= tick]

    # --------------------------------------------------------------- export
    def snapshot(self) -> dict:
        return {
            "tick": self.tick,
            "exfil": self.exfil,
            "attacker_score": self.attacker_score,
            "defender_score": self.defender_score,
            "hosts": {
                name: {
                    "access": self.footholds.get(name, NONE),
                    "discovered": name in self.discovered,
                    "isolated": name in self.isolated,
                    "monitored": name in self.monitored,
                    "confirmed": name in self.confirmed,
                    "suspicion": round(self.suspicion[name], 2),
                    "patched": [v for v in self.hosts[name].vulns if (name, v) in self.patched],
                    "creds_stolen": name in self.creds,
                }
                for name in self.hosts
            },
        }

    def describe(self, side: str) -> str:
        """Plain-text view of the battlefield from one side, used by the LLM agent."""
        lines = [f"Scenario: {self.scenario.title}. Tick {self.tick} of {self.scenario.max_ticks}."]
        if side == ATTACKER:
            lines.append(f"Goal: get root on {self.crown} and exfiltrate its data before the defender stops you.")
            lines.append(f"Exfiltration progress: {int(self.exfil * 100)}%")
            for name, h in self.hosts.items():
                if name not in self.discovered and name not in self.reachable():
                    continue
                access = {NONE: "none", USER: "user", ROOT: "root"}[self.footholds.get(name, NONE)]
                state = "offline" if name in self.isolated else "online"
                weak = ", ".join(f"{v} ({self.scenario.vulns[v].name}, {int(self.scenario.vulns[v].chance * 100)}% success, noise {self.scenario.vulns[v].noise})"
                                 for v in self.open_vulns(name)) if name in self.discovered else "not scanned"
                lines.append(f"- {name} [{h.zone}, value {h.value}{', TARGET' if h.crown else ''}] {state}, your access: {access}, weaknesses: {weak}")
            lines.append("Stolen credentials for: " + (", ".join(sorted(self.creds)) or "none"))
            lines.append("Every action has a chance to trigger an alert; noisy actions are more likely to be noticed.")
        else:
            lines.append(f"Goal: stop the attacker from stealing data from {self.crown} while keeping services online.")
            for name, h in self.hosts.items():
                tags = []
                if name in self.isolated:
                    tags.append("ISOLATED")
                if name in self.confirmed:
                    tags.append("CONFIRMED COMPROMISED")
                if name in self.monitored:
                    tags.append("monitored")
                lines.append(f"- {name} [{h.zone}, value {h.value}{', CROWN JEWEL' if h.crown else ''}] suspicion {self.suspicion[name]:.1f} "
                             f"{' '.join(tags)}, patchable weaknesses: {', '.join(self.patchable_vulns(name)) or 'none'}")
            recent = self.alerts_since(max(0, self.tick - 3))
            lines.append("Recent alerts (some are false positives):")
            lines.extend(f"  tick {a['tick']} {a['severity']} on {a['host']}: {a['text']}" for a in recent[-8:])
            if not recent:
                lines.append("  none")
            lines.append("Isolating a host evicts any attacker on it but costs downtime every tick until restored.")
        return "\n".join(lines)
