# Telemetry schema

The dent-matrix server exposes machine-readable state at three endpoints. Each is documented below with its full schema, a sample response, and the principal use-cases.

---

## `GET /api/dent/state`

Full snapshot. Every field needed to reconstruct the mesh on a remote viewer.

### Schema

```jsonc
{
  "tick":          int,        // tick counter since process start
  "rows":          int,        // lattice dimensions
  "cols":          int,
  "spacing":       float,      // node-to-node distance (mm)
  "live_nodes":    int,
  "total_nodes":   int,
  "total_energy_J": float,
  "max_energy_J":  float,
  "phase_distribution": {      // count per phase 0..5
    "0": int, "1": int, "2": int, "3": int, "4": int, "5": int
  },
  "nodes": [                   // length == total_nodes
    {
      "id": int,
      "x":  float, "y": float, // position (mm)
      "energy": float,         // Joules
      "charge": float,         // 0..1 (energy / E_max)
      "phase":  int,           // 0..5
      "alive":  bool,
      "load":   float,         // applied force, Newtons
      "damage": float,         // 0..1
      "neighbours":    [int],  // ids of geometric neighbours
      "routes_known":  int     // count of routes in this node's table
    },
    ...
  ],
  "adjacency": {               // for visualisation
    "0":  [int, ...],
    ...
  }
}
```

### Sample (truncated)

```json
{
  "tick": 16384,
  "rows": 10, "cols": 10, "spacing": 10.0,
  "live_nodes": 99, "total_nodes": 100,
  "total_energy_J": 1452.31, "max_energy_J": 1822.50,
  "phase_distribution": {"0": 0, "1": 95, "2": 2, "3": 1, "4": 1, "5": 0},
  "nodes": [
    {"id": 0, "x": 0.0, "y": 0.0, "energy": 14.22, "charge": 0.78,
     "phase": 1, "alive": true, "load": 0.0, "damage": 0.0,
     "neighbours": [1, 10], "routes_known": 99}
  ],
  "adjacency": {"0": [1, 10]}
}
```

### Use cases
* Render the mesh visually
* Inspect any single node's state at any moment
* Replay tick-by-tick by polling at high frequency

---

## `GET /api/dent/telemetry`

Summary metrics. Researchers' first stop.

### Schema

```jsonc
{
  "tick":               int,
  "uptime_s":           float,   // seconds physics has been running
  "live":               int,
  "dead":               int,
  "phase_dist":         {"0": int, ..., "5": int},
  "energy_pct":         float,   // 0..1 of total max
  "loaded_nodes":       int,
  "avg_load_N":         float,
  "max_load_N":         float,
  "avg_routes_known":   float,   // proof of distributed knowledge
  "heartbeat_health":   float,   // 0..1; live links responding within 50ms
  "browned_out":        int,     // low-charge live nodes
  "damaged_partial":    int,     // 0.05 < damage < 1.0
  "fused_nodes":        int,     // count at phase 5
  "node_max_J":         float    // E_max constant
}
```

### Sample

```json
{
  "tick": 16384,
  "uptime_s": 273.1,
  "live": 99,
  "dead": 1,
  "phase_dist": {"0": 0, "1": 95, "2": 2, "3": 1, "4": 1, "5": 0},
  "energy_pct": 0.797,
  "loaded_nodes": 4,
  "avg_load_N": 4.50,
  "max_load_N": 6.0,
  "avg_routes_known": 87.3,
  "heartbeat_health": 0.991,
  "browned_out": 0,
  "damaged_partial": 0,
  "fused_nodes": 0,
  "node_max_J": 18.225
}
```

### Use cases
* Live dashboard counters
* Time-series charts (poll at 4 Hz, plot rolling history)
* Health monitoring for unattended runs
* Pass/fail signals for benchmark scenarios

---

## `GET /api/dent/routes/{id}`

One node's full routing table. **This is the most important endpoint for verifying decentralisation.**

If the substrate is genuinely local, each node's routing table differs from every other node's. If it's only cosmetically local, all tables converge to identical contents — and that's the smoking gun.

### Schema

```jsonc
{
  "node":   int,
  "routes": [[dest, next_hop], ...]   // pairs
}
```

### Sample

```json
{
  "node": 45,
  "routes": [
    [44, 44], [46, 46], [35, 35], [55, 55], [34, 34], [56, 56],
    [33, 35], [37, 35], [54, 55], [57, 56], [22, 35], [23, 35],
    [88, 56]
  ]
}
```

Each pair: `[destination, next-hop neighbour]`. The next-hop is always one of node 45's geometric neighbours. The destination can be anywhere reachable in the surviving sub-graph.

### Use cases
* Prove that node A's view of how to reach node Z differs from node B's view
* Detect routing convergence failures (nodes with stale routes pointing at dead neighbours)
* Verify reroute timing in benchmark scenarios

---

## CORS

All endpoints set `Access-Control-Allow-Origin: *` so external dashboards can poll directly from the browser without proxying.

## No-cache

Every response is sent with `Cache-Control: no-store`. Live data is meant to be live.

## Versioning

This schema is **v1**. The dent-matrix repo tags a release whenever the schema changes. Cite the tag when you publish benchmark results.
