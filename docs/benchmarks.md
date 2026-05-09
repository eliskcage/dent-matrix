# Dent Benchmark Scenarios

Standardised, repeatable scenarios. Run the same code, hit the same endpoints, get comparable numbers. The goal is to turn dent-matrix from "a system" into "a platform other implementations can compare against."

Each scenario specifies:

* a **setup** (what state the mesh starts in),
* a **stimulus** (what action you apply),
* **measurements** (what to capture from `/api/dent/state` and `/api/dent/telemetry`),
* and **pass/fail thresholds**.

A reference run script is in [`examples/run_benchmarks.py`](../examples/run_benchmarks.py). All scenarios assume the default 100-node 10×10 lattice; deviations are noted.

---

## 1. random_node_death

Kill N random nodes. Measure how fast the survivors purge stale routes and re-converge.

* **Setup** · default lattice, recharge ON, no load.
* **Stimulus** · `POST /api/dent/damage/{id}` for N random alive node IDs at t=0.
* **Measure** · per-tick count of routes through dead nodes still present in surviving routing tables. Time-to-zero = convergence latency.
* **Pass** · for N=1, mean convergence ≤ 5 ticks (σ ≤ 2). For N=15, ≤ 12 ticks (σ ≤ 4).
* **Fail mode** · convergence not bounded — indicates routing protocol is leaking.

## 2. cascading_overload

Apply load above per-node capacity. Observe whether damage propagates or stays local.

* **Setup** · default lattice, recharge ON.
* **Stimulus** · `POST /api/dent/load/{id}?n=10` on three adjacent corner nodes.
* **Measure** · damage value per node every 10 ticks for 600 ticks (10 s). Count how many additional nodes accumulate damage > 0.1.
* **Pass** · damage stays within the loaded triangle and its 1-hop neighbours. No domino effect to the opposite side of the mesh.
* **Fail mode** · damage spreads laterally indicates the phase rule is not absorbing load correctly.

## 3. partition_recovery

Sever the mesh into two islands by killing a row of nodes. Then heal one node to bridge them. Observe re-merge.

* **Setup** · default lattice, recharge ON.
* **Stimulus** · damage all nodes in row 5 (10 nodes), then 60 ticks later heal node id 50.
* **Measure** · before heal: route diversity per island. After heal: time for cross-island routes to populate.
* **Pass** · cross-island routes re-appear within 8 ticks of the heal event.
* **Fail mode** · routes never re-appear — heartbeat-based learning isn't recovering after a long absence.

## 4. load_transfer

Apply load at one corner. Watch the phase wave propagate through the mesh.

* **Setup** · default lattice.
* **Stimulus** · `POST /api/dent/load/0?n=6` (corner node).
* **Measure** · phase distribution snapshot every 10 ticks for 200 ticks.
* **Pass** · adjacent nodes (1, 10, 11) reach phase ≥ 3 within 10 ticks; distant nodes stay at phase 1.
* **Fail mode** · global phase change indicates the rule is not actually local.

## 5. asymmetry_stress

Introduce one structurally weak edge. Apply load along it. Confirm the substrate routes around the weak edge.

* **Setup** · custom adjacency removing one inner edge (simulator-only feature; in hardware this is the weak coil from `/dent-hw7.html` §1).
* **Stimulus** · sustained 4 N load between the two endpoints of the weak edge.
* **Measure** · phase histogram for the path-around (N3, N5 in the 7-node hardware build) vs the weak-edge path (N0–N4).
* **Pass** · the path-around shows higher phase than the weak-edge path under sustained load.
* **Fail mode** · weak-edge path takes equal or higher load — adaptive coupling isn't reading neighbour stiffness.

## 6. reroute_latency

Probe convergence behaviour as failure cluster size grows.

* **Setup** · default lattice.
* **Stimulus** · for N ∈ {1, 5, 15, 30}, kill N random nodes simultaneously.
* **Measure** · histogram of convergence times across 50 trials per N.
* **Pass** · convergence latency scales sub-linearly with N (N=30 should not be 30× slower than N=1).
* **Fail mode** · super-linear growth — local routing is congested, would not scale to 1000-node panels.

## 7. energy_starvation

Disable the recharge wave and observe brown-out propagation under load.

* **Setup** · default lattice with recharge artificially disabled (modify `dent_mesh.py:step()` step 7 condition).
* **Stimulus** · `POST /api/dent/load/{id}?n=4` on a 3×3 cluster.
* **Measure** · time to first brown-out (energy < 0.5 J) and per-tick count of phase-0 nodes.
* **Pass** · brown-out localises to the loaded cluster; mesh outside stays at phase 1 longer than 30 s.
* **Fail mode** · global energy collapse — neighbour transfer is over-aggressive.

## 8. healing_under_load

Apply damage and load in parallel. Observe whether self-repair survives sustained stress.

* **Setup** · default lattice, recharge ON.
* **Stimulus** · kill 10 random nodes, then immediately apply 6 N load to 5 nodes adjacent to the killed cluster.
* **Measure** · % of original any-to-any routes restored within 20 ticks; phase distribution stability over 600 ticks.
* **Pass** · routes restored ≥ 70%; no secondary failure cascade in the loaded ring.
* **Fail mode** · either routes never recover, or surviving nodes near the damage start dying.

---

## How to run all eight

```bash
python3 examples/run_benchmarks.py --all
```

The script:

1. starts a fresh `dent_server.py` instance on a non-default port,
2. runs each scenario in turn,
3. captures `/api/dent/state` and `/api/dent/telemetry` snapshots into `runs/{scenario}_{timestamp}.json`,
4. computes the pass/fail metric automatically,
5. emits a summary report.

External researchers running the same script on the same revision should produce numerically comparable results within ±5%. Discrepancies larger than that are bugs (please open an issue).

---

## Score format

A run produces:

```json
{
  "scenario": "random_node_death",
  "n_killed": 15,
  "convergence_ticks_mean": 8.2,
  "convergence_ticks_sd": 2.4,
  "passed": true,
  "git_revision": "0c5a3f1",
  "tick_rate_hz": 60,
  "wall_clock_s": 3.7
}
```

Aggregate runs across the eight scenarios into a single JSON array (`runs/results-{date}.json`) and commit it. That's the substrate's score over time.
