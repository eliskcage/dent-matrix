# Architecture

A condensed engineering reference for the dent-matrix substrate primitive. For the full preprint with citations and failure analysis, see [the preprint](https://cortex.shortfactory.shop/dent-paper.html).

## Topology

Hexagonal close-packed lattice. Each interior node has up to 6 geometric neighbours at the same spacing. Edge and corner nodes have 3–4. Default simulator: 10 × 10 = 100 nodes, spacing 10 mm.

```
( 0)( 1)( 2)( 3)( 4)( 5)( 6)( 7)( 8)( 9)
 (10)(11)(12)(13)(14)(15)(16)(17)(18)(19)
( 20)( 21)( 22)( 23)( 24)( 25)( 26)( 27)( 28)( 29)
 (30)(31)(32)(33)(34)(35)(36)(37)(38)(39)
( 40)... rows alternate offset by half-spacing
```

## Node state

Every node carries seven scalars and two maps. **All other knowledge is sampled from neighbours at runtime**:

| field | type | role |
|---|---|---|
| `id` | int | immutable identifier |
| `x, y` | mm | physical position (used only for adjacency at boot) |
| `energy` | Joules | supercapacitor charge (0 ≤ E ≤ E_max ≈ 18.2 J) |
| `phase` | int 0–5 | current magnetic coupling phase |
| `load` | Newtons | applied force at this node |
| `damage` | 0–1 | accumulated wear; 1.0 = destroyed |
| `alive` | bool | derived from damage |
| `last_seen_neighbours` | map[id → time] | when each neighbour last sent a heartbeat |
| `routes` | map[dest → next-hop] | learned destinations and which neighbour to forward through |

## Per-tick algorithm

```
for tick in {1, 2, ...}:
    1. energy gradient transfer between live neighbour pairs (Ohm's law)
    2. each live node decides its own phase via _decide_phase(state)
    3. consume energy proportional to phase squared
    4. accumulate damage if load > 5N at phase < 3
    5. refresh neighbour heartbeat timestamps
    6. detect dead neighbours (timeout) → purge routes through them
    7. import new routes from surviving neighbours' tables
    8. (every 240 ticks) recharge wave delivers energy to low-charge nodes
```

Tick rate: 60 Hz. dt = 1/60 s. Wall-clock matches simulated time.

## The local-only decision rule

```python
def _decide_phase(n):
    if n.energy < E_max * 0.05:    return 0   # browned out
    if n.damage > 0.5:             return 1   # injured — sense only
    if n.load > 8.0:               return 5   # fused permanent
    if n.load > 4.0:               return 4   # rotation lock
    if n.load > 1.5:               return 3   # load-bearing
    if n.load > 0.2:               return 2   # active grip
    return 1                                   # baseline sense
```

**No reference to any other node's state.** The function takes only `n` (self).

## Energy propagation

Between live adjacent nodes `n` and `m`:

```
ΔE(n→m, dt) = (E(n) − E(m)) / R · dt · k
```

where `R = 0.2 Ω` (interconnect resistance) and `k` is a unit-scaling constant. Energy moves toward the lower-potential side. This is computed pairwise for every live edge each tick.

Per-node consumption:

```
dE/dt = −γ · phase²    with γ = 5 × 10⁻⁴ J/tick at phase 5
```

## Heartbeat & routing

Heartbeats: 16 ms period, broadcast to all neighbours. Timeout: 150 ms. The 9× margin absorbs single-frame loss.

Routing: degraded Bellman-Ford that minimises convergence time over hop-count optimality.

```
on heartbeat from neighbour nb with payload routes_nb:
    self.last_seen_neighbours[nb] = now
    for (dest, hop) in routes_nb:
        if dest != self.id and dest not in self.routes:
            self.routes[dest] = nb       # nb is the next-hop, not the dest's hop
```

On timeout of neighbour `m`:

```
remove all entries (dest, hop=m) from self.routes
re-import routes from each surviving neighbour ≠ m
```

## Damage model

```
dD/dt = α  iff  load > 5N AND phase < 3
α ≈ 1/1000 per tick
```

A node operating at the correct phase for its load does not accumulate damage. This couples failure to the phase decision.

## Recharge wave

Every 240 ticks (4 seconds wall-clock) a recharge wave fires:

```
for n in alive_nodes:
    if n.energy < E_max * 0.5:
        n.energy = min(E_max, n.energy + E_max * 0.4)
```

This simulates aluminium-shard delivery. In hardware this is replaced by inductive recharging from a moving fuel cell or a wired bus. The wave is the engineering placeholder.

## Complexity

* Per-tick work per node: O(deg) where deg ≤ 6 → effectively O(1).
* Per-tick work for the whole mesh: O(N · deg) → linear in node count.
* Routing table size per node: bounded by the diameter of the surviving sub-graph; in practice ≤ N entries.
* Memory per node (simulator): ~2 KB.
* Memory per node (hardware target): 32 KB ROM + 8 KB RAM (well within ESP32-C3).

## What this design does NOT do

* No global clock synchronisation.
* No leader election.
* No consensus protocol.
* No network-wide flooding.
* No global optimisation step.
* No central state.

The absence of these is the point. Everything that classical robot controllers depend on — schedulers, central planners, coordinated time — is missing by design. The substrate's only governance is six lines of phase logic and a Bellman-Ford route table.
