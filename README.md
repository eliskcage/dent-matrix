# dent-matrix

**Distributed adaptive coupling on a self-healing electromagnetic lattice.**
Reference implementation of the substrate primitive described in [Chipchase 2026 (preprint)](https://cortex.shortfactory.shop/dent-paper.html).
**DOI:** [10.5281/zenodo.20095798](https://doi.org/10.5281/zenodo.20095798)

A 100-node hexagonal lattice in which each node is a supercapacitor-backed microcontroller with a magnetically coupled neighbour interface. Coupling strength is selected from six discrete phases by a **local-only** decision rule. Energy flows by Ohm's-law gradient. Routing tables are maintained by Bellman-Ford updates from neighbour heartbeats. **No global controller.**

* **Live demo** · <https://cortex.shortfactory.shop/dent2.html>
* **Live telemetry JSON** · <https://cortex.shortfactory.shop/api/dent/telemetry>
* **Preprint** · <https://cortex.shortfactory.shop/dent-paper.html>
* **7-node hardware build** · <https://cortex.shortfactory.shop/dent-hw7.html>

---

## Quick start (one command)

```bash
python3 dent_server.py
```

That's the entire dependency footprint. Stdlib only. No pip install. Tested on Python 3.10–3.12.

The server starts on port `8767` and runs the physics at 60 Hz in a background thread. State is exposed via HTTP. Open another terminal and:

```bash
curl http://localhost:8767/api/dent/telemetry | python3 -m json.tool
```

### Or run as a service

A systemd unit file is included. To install on Debian/Ubuntu:

```bash
sudo cp examples/dent2.service /etc/systemd/system/
sudo cp dent_mesh.py dent_server.py /opt/dent2/
sudo systemctl daemon-reload && sudo systemctl enable --now dent2
```

---

## API

| Endpoint | Method | Returns |
|---|---|---|
| `/api/dent/state` | GET | full snapshot — all 100 node states + adjacency |
| `/api/dent/telemetry` | GET | summary metrics — energy %, heartbeat health, phase distribution |
| `/api/dent/routes/{id}` | GET | one node's routing table (`dest → next-hop`) |
| `/api/dent/health` | GET | service liveness + tick counter |
| `/api/dent/damage/{id}` | POST | mark a node dead |
| `/api/dent/heal/{id}` | POST | revive a node |
| `/api/dent/load/{id}?n=6` | POST | apply load in newtons |
| `/api/dent/clear-loads` | POST | clear all applied loads |
| `/api/dent/recharge` | POST | top up all live nodes to E_max |

Schema: [docs/telemetry-schema.md](docs/telemetry-schema.md)

---

## What the substrate does

| Behaviour | Implementation | Verified by |
|---|---|---|
| Adaptive structural coupling | Per-node phase 0–5 chosen from charge + load + damage | `/api/dent/state` phase field |
| Local-only decisions | Each node sees ≤6 neighbours, no global state | `dent_mesh.py:_decide_phase()` |
| Self-repair routing | Heartbeat timeout (150 ms) → route purge → re-import from survivors | `dent_mesh.py:step()` step 6 |
| Graceful failure | Sub-graph keeps running with arbitrary nodes dead | benchmark `random_node_death` |
| Energy flow | Ohm's-law gradient between neighbours; phase² consumption | `dent_mesh.py:step()` step 1 |
| Damage accumulation | `load > 5N at phase < 3` increments damage; at 1.0 node dies | `dent_mesh.py:step()` step 4 |

---

## Benchmarks

Standardised repeatable scenarios that anyone can run and compare. See [docs/benchmarks.md](docs/benchmarks.md).

```
random_node_death      · kill N random nodes, measure reroute latency
cascading_overload     · apply load > capacity, observe damage propagation
partition_recovery     · split mesh into two islands, heal bridge, observe re-merge
load_transfer          · apply load at one corner, watch phase wave propagate
asymmetry_stress       · introduce one weak edge, observe load detour
reroute_latency        · 1, 5, 15 simultaneous deaths — distribution of recovery times
energy_starvation      · disable recharge, measure brown-out propagation
healing_under_load     · damage + load in parallel, observe self-repair under stress
```

Each scenario has expected outputs, metrics, and pass/fail thresholds.

---

## Architecture

* [docs/architecture.md](docs/architecture.md) — node model, decision rules, topology, complexity analysis
* [docs/telemetry-schema.md](docs/telemetry-schema.md) — JSON schemas for `/state` and `/telemetry`
* [docs/hardware-roadmap.md](docs/hardware-roadmap.md) — M1 through M5 milestones with measurement criteria
* [docs/benchmarks.md](docs/benchmarks.md) — the eight standardised scenarios

---

## Hardware path

The simulator's parameters match a real per-node BOM:

* ESP32-C3-MINI-1 (RISC-V MCU + ESP-NOW radio)
* 5 F · 2.7 V supercapacitor (Eaton HV)
* Allegro A1324 Hall-effect sensor
* TI DRV8837 H-bridge for coil polarisation
* TI TPS61023 boost converter
* 2-layer PCB (JLCPCB Q100)

**Per node ≈ £3.83 in single quantities.** Full 7-node demonstrator: **£129 with borrowed force gauge**, £579 standalone. Build doc: [/dent-hw7.html](https://cortex.shortfactory.shop/dent-hw7.html).

---

## Citing

If you use this in research, please cite the preprint:

```bibtex
@misc{chipchase2026dent,
  author       = {Chipchase, Daniel},
  title        = {Distributed Local-Only Adaptive Coupling
                  in a Self-Healing Electromagnetic Lattice},
  howpublished = {\url{https://cortex.shortfactory.shop/dent-paper.html}},
  year         = {2026},
  month        = {May}
}
```

---

## License

[Apache 2.0](LICENSE) — use it, fork it, build the hardware, publish your benchmark numbers.

---

## What this project is **not**

This repository implements a single substrate primitive: distributed adaptive coupling with self-repair. It is not a claim about consciousness, biology, AGI, or programmable matter at full scale. Higher-order claims live elsewhere; this codebase is restricted to one engineering observable.

The goal is for external researchers to clone, run, instrument, falsify, and improve.

— ShortFactory Research, Somerset UK · 2026
