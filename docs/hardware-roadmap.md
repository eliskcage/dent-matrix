# Hardware Roadmap

The simulator is the reference. The hardware path verifies the primitive in physical space. Each milestone has explicit measurement criteria; do not advance without all checks passing.

The build doc for **M1** (which is the first physical proof) is hosted alongside the live demo: <https://cortex.shortfactory.shop/dent-hw7.html>.

---

## M1 — 7-node observability-first demonstrator

* **Layout** · 1 centre node + 6 outer nodes, with one intentionally weak edge to make adaptive routing visible.
* **Goal** · prove distributed adaptive coupling under physical load. Nothing else.
* **Cost** · £129 with borrowed force gauge; £579 standalone.
* **Time** · ≈ 6 weeks PCB + assembly + bring-up + measurement.
* **Pass criteria** ·
  1. Mean reroute latency under 100 ms with σ < 30 ms across 50 trials of single-node death.
  2. Phase thresholds match preprint §3.1 within ±0.5 N at every transition.
  3. Supercap recovery returns nodes to phase 1 in under 250 ms after pulse injection.
  4. Video shows visible re-routing of load away from the weak edge with no firmware adjustment.
* **Datasets to produce** · `runs/m1-p1.json` (reroute latency histogram) · `runs/m1-p2.json` (phase vs load curves) · `runs/m1-p3.json` (recovery latency) · `runs/m1-p4.mp4` (asymmetry demonstration).
* **Done definition** · all four pass; data committed to the repo under `runs/`.

---

## M2 — 19-node panel · adjustable coil current

* **Layout** · two concentric hex rings around the centre, 19 nodes, all edges full-strength.
* **Goal** · the inflection point. Once a panel under physical load demonstrates stiffness modulation tracking the simulator's phase rule, the substrate's physical legitimacy is established.
* **Required measurements** ·
  * coupling force vs current curves (every coil, every phase)
  * stiffness modulation range (phase 0 vs phase 5)
  * failure thresholds (when does the coil saturate / overheat?)
  * vibration propagation (impulse-response of one node felt at distant nodes)
  * fatigue cycles (time-to-failure under repeated phase 5)
  * thermal expansion (temperature vs sustained phase)
* **Done definition** · all six metric tables published. Failure modes catalogued.
* **Why this matters** · this is the milestone that converts the substrate from "interesting simulation" to "inspectable physical system". Universities, DARPA-style programmes, prosthetics groups, and adaptive manufacturing researchers begin engaging at M2.

---

## M3 — 100-node panel · simulator parity

* **Layout** · matches the default 10×10 simulator.
* **Goal** · 1:1 parity between simulation and hardware. Same eight benchmarks (`docs/benchmarks.md`) producing comparable numbers.
* **Required measurements** ·
  * topology degradation maps (which subset survives N random kills?)
  * energy efficiency curves (Joules per useful tick)
  * fault-tolerance scaling (how does survival rate grow with N?)
  * adaptive grip measurements (force gauge sweeps across the panel)
  * mesh density vs resilience (compare 100-node hex vs 100-node random)
* **Done definition** · benchmark suite passes within ±10% of simulator predictions.

---

## M4 — Closed-loop charge transport (mobile shard delivery)

* **Goal** · prove the metabolic loop closes. A pre-charged "shard" travels across the lattice and recharges low-charge nodes en route.
* **Hardware change** · adds aluminium-foil mobile shards moved by sequential coil polarisation; replaces the simulated 4-second recharge wave.
* **Required measurements** · delivered Joules per shard cycle · transit latency · shard loss rate · energy efficiency of transport vs static recharge.
* **Why this matters** · this is the first step where the substrate's "transport and structure are the same system" claim becomes physical.

---

## M5 — 3D folded lattice · origami locomotion

* **Goal** · 3D folded scaffold capable of locomotion via coordinated phase changes along folding hinges.
* **Required measurements** · reconfiguration time · locomotion velocity · payload capacity · power per metre travelled.
* **Why this matters** · the substrate becomes a body, not a panel. Beyond M5 the work crosses into morphogenesis (the speculative phase of the four-phase roadmap).

---

## Evidence collection (start now, not at M2)

Per GPT 9 May 2026 advice: time-series evidence of evolution matters as much as endpoint results. From M1 onward:

* Every test run produces a JSON dataset committed to `runs/`.
* Every demonstrator session is video-recorded and uploaded to the public repo.
* Every failure mode encountered is logged in `runs/failures-log.md` with its symptom, hypothesised cause, and resolution.
* Every change to `dent_mesh.py` or firmware that alters benchmark numbers is git-tagged.

The progression *is* the result. Investors, researchers, and reviewers care about the maturity arc as much as the final state.
