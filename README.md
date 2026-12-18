<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:060A07,55:1B3A26,100:C8F58A&height=200&section=header&text=Ai-Arena&fontSize=62&fontColor=C8F58A&fontAlignY=36&desc=Attacker%20vs%20defender%20AI%20agents%20on%20a%20simulated%20network&descSize=16&descAlignY=58" width="100%" alt="Ai-Arena"/>
</p>

<p align="center">
  <a href="https://github.com/RiyadhAlotaibi/Ai-Arena/actions/workflows/tests.yml"><img src="https://github.com/RiyadhAlotaibi/Ai-Arena/actions/workflows/tests.yml/badge.svg" alt="Tests"/></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-C8F58A?style=flat-square&labelColor=0C120E&logo=python&logoColor=C8F58A" alt="Python 3.10+"/>
  <img src="https://img.shields.io/badge/AI%20agents-RL%20%2B%20LLM-C8F58A?style=flat-square&labelColor=0C120E" alt="AI agents"/>
  <img src="https://img.shields.io/badge/MITRE-ATT%26CK%20mapped-C8F58A?style=flat-square&labelColor=0C120E" alt="MITRE ATT&CK"/>
  <img src="https://img.shields.io/badge/license-MIT-C8F58A?style=flat-square&labelColor=0C120E" alt="MIT license"/>
</p>

Ai-Arena is a battleground where an **attacker agent** and a **defender agent** fight over a simulated company network, one move each per turn. The attacker tries to break in, escalate, move laterally and steal the crown jewels. The defender reads noisy alerts, investigates, isolates, patches and rotates credentials, while keeping the business online.

The agents learn from each other. Reinforcement learning agents train by self-play against each other and against hand-written experts, and starting from zero knowledge they learn to **play level with the experts** on both sides of the board. A Claude-powered LLM agent can step into either seat and explain every move it makes.

<p align="center">
  <img src="docs/battle.jpg" width="92%" alt="Ai-Arena live battle dashboard"/>
</p>

> Everything runs inside a simulation. Hosts, weaknesses and attacks are abstract game objects with probabilities. No real system is scanned or exploited, which is what lets the arena play thousands of matches a minute for training.

## Results

30,000 self-play episodes on a laptop (about 5 minutes), then a round-robin tournament of 40 games per matchup across all three networks.

| Agent | Side | Elo | Win rate |
|:---|:---|---:|---:|
| heuristic | defender | 1257 | 63.6% |
| q (learned) | attacker | 1205 | 78.1% |
| heuristic | attacker | 1115 | 68.9% |
| q (learned) | defender | 1101 | 46.7% |
| random | attacker | 894 | 42.8% |
| random | defender | 428 | 0.0% |

Attacker win rate by matchup (rows attack, columns defend):

| | random | heuristic | q |
|:---|:---:|:---:|:---:|
| **random** | 100% | 3% | 25% |
| **heuristic** | 100% | 53% | 53% |
| **q** | 100% | 53% | 82% |

What the numbers show:

- Both learners start at the level of random play (4% and 0% against the experts) and climb to parity with the hand-written experts: the learned attacker wins 54% against the expert defender, the same as the expert attacker does.
- The learned attacker beats the learned defender 82% of the time, so in self-play attack is currently ahead of defense.
- The learned defender still loses a quarter of its games to a random attacker. Defending against noisy, unpredictable play is the hardest part of the game and the main target for the next round of work.

Run `ai-arena train` and `ai-arena tournament --save` to reproduce these numbers.

## How a match works

```text
 Internet ----> DMZ ----------------> Internal -----------> Crown jewels
 attacker      web, mail, VPN        workstations, apps      domain controller,
               (entry points)        file servers            customer database
```

Every turn the attacker moves first and the defender answers.

| Attacker moves | MITRE ATT&CK | Defender moves | Effect |
|:---|:---:|:---|:---|
| Scan a reachable host | T1046 | Investigate a host | Confirms or clears it (more accurate when monitored) |
| Exploit a weakness | T1190, T1210, T1566, T1133, T1611, ... | Isolate a host | Evicts the attacker, costs downtime every turn |
| Escalate privileges | T1068 | Restore a host | Rebuilds it from a clean image |
| Dump credentials | T1003 | Patch a weakness | Closes it for good (human weaknesses such as phishing cannot be patched) |
| Move laterally with stolen credentials | T1021 | Monitor a host | Extra sensors, alerts fire more often there |
| Exfiltrate from the crown jewel | T1041 | Rotate credentials | Every stolen credential becomes useless |

**The attacker wins** by finishing exfiltration from the crown jewel host, or if the defender takes so much of the network offline that the business stops (60 points of downtime).
**The defender wins** by holding out until time runs out, or by closing every way in.

The defender never sees the attacker directly. It only sees alerts, and every attacker move has a chance to trigger one depending on how noisy it is. A quarter of the turns also produce a false positive, so the defender has to decide what is worth chasing.

## The agents

| Agent | How it plays |
|:---|:---|
| `random` | Any legal move. The floor every other agent has to beat. |
| `heuristic` | Hand-written expert rules: a kill chain for the attacker, a SOC playbook for the defender. |
| `q` | Reinforcement learning (Q-learning over abstract features), trained by self-play. Because it learns on features such as zone, privilege and noise instead of host names, one model plays every network. |
| `llm` | Claude reads the battlefield as text, picks a move with structured output and explains why. Falls back to the expert for a move if the API is unavailable. |

### Self-play training

Each training episode picks a random network and pairs each learner with an opponent from a pool: the other learner (both update), the expert, or random play. A mixed pool stops either side from overfitting to one opponent. Every 1,500 episodes both learners play greedy matches against the experts, which produces the learning curve on the dashboard.

## Quick start

```bash
git clone https://github.com/RiyadhAlotaibi/Ai-Arena.git
cd Ai-Arena
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .

ai-arena battle --attacker q --defender heuristic --scenario corporate
ai-arena serve                     # dashboard on http://127.0.0.1:8000
```

Trained models ship with the repository, so the `q` agents work right away. To train your own and refresh the leaderboard:

```bash
ai-arena train --episodes 30000     # about 3 minutes on a laptop
ai-arena tournament --games 40 --save
```

### Using the LLM agent

```bash
pip install -e ".[llm]"
ant auth login                      # or set ANTHROPIC_API_KEY
ai-arena battle --attacker llm --defender q
```

The model defaults to `claude-opus-5-5` and can be changed with `AIARENA_LLM_MODEL`. Each move is one API call, so a full match is up to about 140 calls.

## Networks

| Network | Hosts | Turns | Story |
|:---|:---:|:---:|:---|
| `corporate` | 9 | 70 | Web, mail and VPN servers, workstations, a file server, a domain controller and the customer database |
| `startup` | 5 | 45 | A web app, a CI server, a developer laptop, a cloud account and the production database |
| `cloud` | 6 | 60 | An API gateway, a CI runner, Kubernetes nodes, a secrets vault and an object store |

Networks are plain JSON files in [`aiarena/scenarios`](aiarena/scenarios). Add a file and it shows up in the CLI and the dashboard.

## REST API

| Method | Endpoint | Description |
|:---|:---|:---|
| `POST` | `/api/battle` | Run a match: `{"scenario", "attacker", "defender", "seed"}`. Returns every frame for replay |
| `GET` | `/api/scenarios` | Networks with hosts, links and weaknesses |
| `GET` | `/api/agents` | Agents and whether each is available |
| `GET` | `/api/leaderboard` | Elo ratings and the matchup matrix |
| `GET` | `/api/training` | The self-play learning curve |

Matches are deterministic for a given seed, so any battle can be replayed exactly.

## Project layout

```text
aiarena/
  env.py          the simulated network, moves, alerts and win conditions
  match.py        runs a match, hands out rewards, records frames
  agents/         random, heuristic, Q-learning and LLM agents
  training.py     self-play training loop and evaluation
  tournament.py   round-robin tournament with Elo ratings
  api.py          FastAPI server
  static/         live battle dashboard (single page, no build step)
  scenarios/      network definitions
  models/         trained Q-tables, leaderboard and learning curve
tests/            environment rules, agents, training and API
```

## Roadmap

- Deep RL agents (DQN, PPO) on graph features
- LLM vs LLM matches with memory across turns
- Scenario editor in the dashboard
- Export of attack paths to MITRE ATT&CK Navigator layers

## Author

**Riyadh Alotaibi**, IT expert, AI specialist and database engineer based in Riyadh, Saudi Arabia.

[![GitHub](https://img.shields.io/badge/GitHub-RiyadhAlotaibi-C8F58A?style=flat-square&labelColor=0C120E&logo=github&logoColor=C8F58A)](https://github.com/RiyadhAlotaibi)

If you use Ai-Arena in your work or build on it, please keep the copyright notice and credit the original author.

## License

Copyright (c) 2026 Riyadh Alotaibi. Released under the [MIT License](LICENSE).
