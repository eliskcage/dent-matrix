# SPEC-M1 · Frozen Architecture (9 May 2026)

This document is **the contract** between the simulator and the M1 hardware build. Every parameter below is locked. **No redesign during build.** If a value changes, it changes here first, the simulator updates to match, and a new SPEC-M1a / SPEC-M2 is written.

The point of the freeze is to gather physical truth, not to optimise abstractions.

---

## 1. Lattice geometry

| Parameter | Value | Notes |
|---|---|---|
| Topology | hexagonal close-packed | row offset = 0.5 × spacing on alternate rows |
| Default size (sim) | 10 × 10 = 100 nodes | smaller meshes scale parameters proportionally |
| M1 hardware size | 7 nodes (1 centre + 6 outer) | with one intentionally weak edge |
| Node spacing | 15 mm centre-to-centre | hardware target |
| Node footprint | 30 × 30 mm 2-layer PCB | FR-4, 1.6 mm thick, ENIG finish |

## 2. Node energy storage

| Parameter | Value |
|---|---|
| Capacitor | 5 F · 2.7 V supercapacitor (Eaton HV) |
| E_max | 0.5 · C · V² ≈ **18.225 J** |
| Brown-out threshold | E < 0.05 · E_max ≈ 0.91 J → forced phase 0 |
| Recharge target | top-up to E_max when E < 0.5 · E_max |

## 3. Phase coupling

Six discrete phases. Names and triggers are **locked**.

| Phase | Name | Trigger | Coil current target |
|---|---|---|---|
| 0 | Dormant | E < 0.05 · E_max OR no neighbour | 0 mA |
| 1 | Sensing | baseline (no other condition met) | 50 mA |
| 2 | Active grip | load > 0.2 N | 250 mA |
| 3 | Load-bearing | load > 1.5 N | 500 mA |
| 4 | Rotation lock | load > 4 N | 900 mA |
| 5 | Fused permanent | load > 8 N | 1400 mA |

Damaged-node override: `if D > 0.5 → return phase 1` (sense only, do not bear load).

## 4. Coil geometry

| Coil class | Wire | Turns | Core | DC resistance |
|---|---|---|---|---|
| STANDARD (×11 of 12) | 1.0 mm enamelled copper | 30 | 6 mm OD ferrite, 5 mm long | ≈ 1.0 Ω |
| WEAK (×1, edge N0–N4) | 0.5 mm enamelled copper | 15 | 6 mm OD ferrite, 5 mm long | ≈ 2.0 Ω |

Coils mount on 2.54 mm header pins. Removable.

## 5. H-bridge driver

| Parameter | Value |
|---|---|
| Part | TI DRV8837 |
| Polarisation flip duration | 11 ns (datasheet typ.) |
| PWM frequency for phase modulation | 20 kHz |
| Per-phase PWM duty (computed at runtime) | `phase × 51` (0–255 range) |

## 6. Magnetic sense

| Parameter | Value |
|---|---|
| Part | Allegro A1324 (linear Hall, 5 mT FS) |
| Mounting | opposite side of PCB from coil, copper pour shielding |
| Sample rate | 100 Hz (10 ms ADC interval) |
| Software gating | ignore reading for 100 µs after each H-bridge flip |

## 7. Communication

| Parameter | Value | Why locked |
|---|---|---|
| Radio | ESP-NOW (2.4 GHz, peer-mode) | no router needed; per-node decision |
| Heartbeat period | **16 ms** (62.5 Hz) | matches sim tick at 60 Hz close enough |
| Heartbeat timeout | **150 ms** | 9× heartbeat period absorbs single-frame loss |
| Frame format | `[node_id (1B)] + [route_pairs (2 × n_routes B)]` | total ≤ 64 bytes |
| Max neighbours | 6 | hex topology limit |
| Channel | 1 (default) | move to less-congested if interference observed |

## 8. Routing policy

Local-only Bellman-Ford with no hop-count optimisation:

```python
# pseudocode — see dent_mesh.py for canonical implementation
on heartbeat_recv(nb_id, routes_nb):
    for (dest, hop) in routes_nb:
        if dest != self.id and dest not in self.routes:
            self.routes[dest] = nb_id   # next hop is the sender

on neighbour_timeout(dead_id):
    self.routes = {d: h for d, h in self.routes.items() if h != dead_id}
    # next heartbeat from a survivor will repopulate
```

## 9. Damage model

```
dD/dt = α  iff  load > 5 N AND phase < 3
α = 1 / 1000 ticks per second
threshold for permanent failure: D ≥ 1.0
```

## 10. Tick rate

| Layer | Rate |
|---|---|
| Physics simulation tick | **60 Hz** |
| Hardware control loop | **62.5 Hz** (matches heartbeat period 16 ms) |
| Telemetry sampling | 10 Hz (one packet per 100 ms) |
| External polling cap | 4 Hz recommended (avoid radio congestion) |

## 11. Recharge wave

| Parameter | Value |
|---|---|
| Period (sim) | every 240 ticks ≈ 4 s wall-clock |
| Hardware analogue | external bench supply pulse OR moving shard (M4) |
| Per-pulse energy | up to 0.4 · E_max per low-charge node |

## 12. Telemetry schema lock

The HTTP API schema is **v1**. Any breaking change requires a new endpoint path (`/api/v2/dent/...`) and a deprecation cycle of at least 30 days on the v1 path.

Locked endpoints:
- `GET  /api/dent/state`
- `GET  /api/dent/telemetry`
- `GET  /api/dent/routes/{id}`
- `GET  /api/dent/health`
- `POST /api/dent/damage/{id}`
- `POST /api/dent/heal/{id}`
- `POST /api/dent/load/{id}?n=<float>`
- `POST /api/dent/clear-loads`
- `POST /api/dent/recharge`

All responses include header `Dent-Schema-Version: v1`.

## 13. Benchmark commitments

The eight scenarios in `docs/benchmarks.md` are locked at v1. Adding scenarios is fine; renaming, removing, or changing pass thresholds requires a new SPEC.

## 14. Naming

Locked terms used across simulator, preprint, build doc, research portal, telemetry, and code:

| Term | Definition |
|---|---|
| **node** | a single PCB; the irreducible unit |
| **lattice** | the connected set of nodes |
| **edge** | a coil between two adjacent nodes (physical) or an entry in `adjacency[id]` (sim) |
| **phase** | integer 0–5 indicating current coupling intensity |
| **load** | applied force in Newtons at a node |
| **damage** | accumulator 0–1 representing wear from over-load |
| **heartbeat** | the 16-ms broadcast announcing presence + routes |
| **route** | a (destination_id, next_hop_id) entry in a node's routing table |
| **substrate** | the lattice as a whole considered as a computational + structural medium |
| **brown-out** | E < 5% of E_max condition forcing phase 0 |
| **fused** | phase 5 sustained coupling |
| **stiffness/W** | Newton-resistance produced per Watt drawn (the M2-onward dominant metric) |

These terms do **not** drift across documents. Any future doc that uses them must match this glossary.

## 15. What this document is NOT

It is not a roadmap. It is not aspirational. It is the **frozen description of what M1 builds against**.

If your build encounters a parameter not specified here, write the parameter into this file with rationale before continuing. **No silent additions.**

---

**Frozen by:** Daniel Chipchase, ShortFactory Research
**Date:** 9 May 2026
**Sim revision matched:** v0.1.0 (commit 1ef07a3c)
**Next change:** SPEC-M1a or SPEC-M2 only after physical bring-up.
