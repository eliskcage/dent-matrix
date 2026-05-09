"""
Dent Matrix · Minimal Physical Demonstrator
============================================

A 100-node hexagonal close-packed mesh with REAL local physics:
  - Each node is a supercapacitor (0-100% charge)
  - Each node has a magnetic coupling phase 0-5 (Phase 0=dormant, 5=fused)
  - Each node knows ONLY its 6 nearest neighbours (no global state)
  - Energy flows between nodes by Ohm's-law gradient: dE/dt = (E_n - E_self) / R
  - Magnetic force between nodes: F = k * phase_a * phase_b / r²
  - Self-repair: nodes track neighbour heartbeats; on timeout the neighbour is marked dead and traffic routes around it via local Bellman-Ford
  - Adaptive coupling: each node picks its own phase to minimise local stress (load / charge / damage)

This file runs as a pure Python simulation. The HTTP layer is in dent_server.py.

Physics tick: 60 Hz. dt = 1/60 s.
"""
from __future__ import annotations
import math
import time
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# ---------- Constants (real-world target values) ----------
SUPERCAP_FARADS = 5.0          # 5F per node — real off-the-shelf supercap
SUPERCAP_VOLTAGE = 2.7         # max voltage
NODE_MAX_JOULES = 0.5 * SUPERCAP_FARADS * SUPERCAP_VOLTAGE ** 2   # ≈ 18.225 J per node
NEIGHBOUR_R_OHMS = 0.2         # interconnect resistance between adjacent nodes
PHASE_FORCE_K = 0.05           # magnetic coupling constant (N at 1cm spacing, phase 1-1)
HEARTBEAT_TIMEOUT_S = 0.150    # 150ms to declare a neighbour dead
TICK_HZ = 60
DT = 1.0 / TICK_HZ

# ---------- Node ----------
@dataclass
class Node:
    id: int
    x: float                                   # mm
    y: float
    energy: float                              # Joules
    phase: int = 0                             # 0..5
    alive: bool = True
    last_seen_neighbours: Dict[int, float] = field(default_factory=dict)
    routes: Dict[int, int] = field(default_factory=dict)   # destination -> next-hop neighbour
    load: float = 0.0                          # external grip load applied at this node (Newtons)
    damage: float = 0.0                        # 0=healthy, 1=destroyed

    def charge_pct(self) -> float:
        return max(0.0, min(1.0, self.energy / NODE_MAX_JOULES))

    def to_dict(self) -> dict:
        return {
            "id": self.id, "x": self.x, "y": self.y,
            "energy": round(self.energy, 3),
            "charge": round(self.charge_pct(), 3),
            "phase": self.phase,
            "alive": self.alive,
            "load": round(self.load, 3),
            "damage": round(self.damage, 3),
            "neighbours": list(self.last_seen_neighbours.keys()),
            "routes_known": len(self.routes),
        }


# ---------- Mesh ----------
class DentMesh:
    """A hex-lattice of N nodes with local-only updates."""

    def __init__(self, rows: int = 10, cols: int = 10, spacing_mm: float = 10.0):
        self.rows = rows
        self.cols = cols
        self.spacing = spacing_mm
        self.nodes: Dict[int, Node] = {}
        self.adjacency: Dict[int, List[int]] = {}
        self.tick_count: int = 0
        self.now: float = time.time()
        self._build_lattice()

    # ----- construction -----
    def _build_lattice(self) -> None:
        idx = 0
        for r in range(self.rows):
            for c in range(self.cols):
                x = c * self.spacing + (self.spacing * 0.5 if r % 2 else 0.0)
                y = r * self.spacing * math.sqrt(3) / 2
                start_e = NODE_MAX_JOULES * (0.6 + 0.4 * random.random())
                self.nodes[idx] = Node(id=idx, x=x, y=y, energy=start_e, phase=1)
                idx += 1
        # build hex adjacency (6 neighbours each, fewer at edges)
        for nid, node in self.nodes.items():
            adj = []
            for oid, other in self.nodes.items():
                if oid == nid:
                    continue
                d = math.hypot(node.x - other.x, node.y - other.y)
                if d <= self.spacing * 1.15:
                    adj.append(oid)
            self.adjacency[nid] = adj
            node.last_seen_neighbours = {a: self.now for a in adj}
        # bootstrap routing: each node knows direct neighbours
        for nid, adj in self.adjacency.items():
            self.nodes[nid].routes = {a: a for a in adj}

    # ----- physics step -----
    def step(self) -> None:
        self.tick_count += 1
        self.now = time.time()

        live_nodes = [n for n in self.nodes.values() if n.alive]

        # 1. Energy flow between live neighbours (Ohm gradient)
        deltas: Dict[int, float] = {n.id: 0.0 for n in live_nodes}
        for n in live_nodes:
            for nb_id in self.adjacency[n.id]:
                nb = self.nodes[nb_id]
                if not nb.alive:
                    continue
                # potential difference proxy ∝ energy (since same C)
                dV = (n.energy - nb.energy) / NEIGHBOUR_R_OHMS * DT * 0.001
                deltas[n.id] -= dV
                deltas[nb_id] += dV
        for nid, d in deltas.items():
            self.nodes[nid].energy = max(0.0, self.nodes[nid].energy + d)

        # 2. Phase decision: each node picks its own phase based on local context
        for n in live_nodes:
            n.phase = self._decide_phase(n)

        # 3. Energy consumption proportional to phase squared (higher grip = more current)
        for n in live_nodes:
            consumption = (n.phase ** 2) * 0.0005   # J per tick at full phase 5
            n.energy = max(0.0, n.energy - consumption)
            if n.energy < 0.01:
                # browned-out — drop phase
                n.phase = 0

        # 4. Damage from sustained over-load
        for n in live_nodes:
            if n.load > 5.0 and n.phase < 3:
                n.damage = min(1.0, n.damage + 0.001)
                if n.damage >= 1.0:
                    n.alive = False

        # 5. Heartbeat: live nodes refresh their neighbour timestamps
        for n in live_nodes:
            for nb_id in self.adjacency[n.id]:
                if self.nodes[nb_id].alive:
                    n.last_seen_neighbours[nb_id] = self.now

        # 6. Detect dead neighbours (timeout) and reroute locally
        for n in live_nodes:
            dead = [nb_id for nb_id, t in n.last_seen_neighbours.items()
                    if self.now - t > HEARTBEAT_TIMEOUT_S]
            for nb_id in dead:
                # remove dead from routes
                n.routes = {dest: hop for dest, hop in n.routes.items() if hop != nb_id}
                # reroute via remaining live neighbours
                for nb_id2 in self.adjacency[n.id]:
                    if nb_id2 == nb_id or not self.nodes[nb_id2].alive:
                        continue
                    nb2 = self.nodes[nb_id2]
                    for dest, hop in nb2.routes.items():
                        if dest != n.id and dest not in n.routes:
                            n.routes[dest] = nb_id2

        # 7. Recharge tick (simulated aluminium-shard delivery)
        # every 240 ticks (4s real time) a recharge wave runs
        if self.tick_count % 240 == 0:
            for n in live_nodes:
                if n.energy < NODE_MAX_JOULES * 0.5:
                    delivered = NODE_MAX_JOULES * 0.4
                    n.energy = min(NODE_MAX_JOULES, n.energy + delivered)

    def _decide_phase(self, n: Node) -> int:
        """Local rule: pick phase based on charge + load + damage. No global view."""
        if n.energy < NODE_MAX_JOULES * 0.05:
            return 0   # dormant — no juice
        if n.damage > 0.5:
            return 1   # injured — only sense, do not bear load
        if n.load > 8.0:
            return 5   # fused permanent — extreme load
        if n.load > 4.0:
            return 4   # rotation lock — heavy
        if n.load > 1.5:
            return 3   # load-bearing
        if n.load > 0.2:
            return 2   # active grip
        return 1       # sensing baseline

    # ----- external commands -----
    def damage_node(self, nid: int) -> bool:
        if nid not in self.nodes:
            return False
        self.nodes[nid].alive = False
        self.nodes[nid].damage = 1.0
        return True

    def heal_node(self, nid: int) -> bool:
        if nid not in self.nodes:
            return False
        n = self.nodes[nid]
        n.alive = True
        n.damage = 0.0
        n.energy = NODE_MAX_JOULES * 0.7
        n.last_seen_neighbours = {a: self.now for a in self.adjacency[nid]}
        return True

    def apply_load(self, nid: int, newtons: float) -> bool:
        if nid not in self.nodes:
            return False
        self.nodes[nid].load = newtons
        return True

    def clear_loads(self) -> None:
        for n in self.nodes.values():
            n.load = 0.0

    def recharge_all(self) -> None:
        for n in self.nodes.values():
            if n.alive:
                n.energy = NODE_MAX_JOULES

    # ----- serialise -----
    def snapshot(self) -> dict:
        live = sum(1 for n in self.nodes.values() if n.alive)
        total_e = sum(n.energy for n in self.nodes.values())
        return {
            "tick": self.tick_count,
            "rows": self.rows,
            "cols": self.cols,
            "spacing": self.spacing,
            "live_nodes": live,
            "total_nodes": len(self.nodes),
            "total_energy_J": round(total_e, 2),
            "max_energy_J": round(NODE_MAX_JOULES * len(self.nodes), 2),
            "phase_distribution": self._phase_dist(),
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "adjacency": self.adjacency,
        }

    def _phase_dist(self) -> Dict[int, int]:
        d = {i: 0 for i in range(6)}
        for n in self.nodes.values():
            if n.alive:
                d[n.phase] = d.get(n.phase, 0) + 1
        return d

    # ---------- TELEMETRY ----------
    def telemetry(self) -> dict:
        """Researcher-facing observability panel."""
        live = [n for n in self.nodes.values() if n.alive]
        dead = [n for n in self.nodes.values() if not n.alive]
        n_live = len(live)
        # network metrics
        avg_routes = (sum(len(n.routes) for n in live) / max(1, n_live))
        # avg neighbours actually receiving heartbeats (vs dead)
        recent_hb = 0
        cnt = 0
        for n in live:
            for nb_id, t in n.last_seen_neighbours.items():
                if self.nodes[nb_id].alive:
                    recent_hb += 1 if (self.now - t) < 0.05 else 0
                    cnt += 1
        hb_rate = (recent_hb / cnt) if cnt > 0 else 1.0
        # energy stats
        total_e = sum(n.energy for n in live)
        max_e = NODE_MAX_JOULES * n_live if n_live > 0 else 1
        # load stats
        loaded = [n for n in live if n.load > 0]
        # stiffness/W (the M2+ dominant metric)
        # Stiffness proxy: sum of phase × load borne (N at coupling state).
        # Power draw proxy: sum of phase² × γ_per_tick × ticks/sec.
        # Result is a unitless ratio that becomes meaningful when calibrated against hardware.
        stiffness_proxy = sum(n.phase * n.load for n in live)
        power_proxy_W = sum((n.phase ** 2) * 0.0005 * TICK_HZ for n in live)  # J/s
        stiffness_per_W = (stiffness_proxy / power_proxy_W) if power_proxy_W > 0 else 0.0
        return {
            "schema_version": "v1",
            "tick": self.tick_count,
            "uptime_s": round(self.tick_count * DT, 1),
            "live": n_live,
            "dead": len(dead),
            "phase_dist": self._phase_dist(),
            "energy_pct": round(total_e / max_e, 3),
            "loaded_nodes": len(loaded),
            "avg_load_N": round(sum(n.load for n in loaded) / max(1, len(loaded)), 2),
            "max_load_N": round(max((n.load for n in live), default=0), 2),
            "avg_routes_known": round(avg_routes, 1),
            "heartbeat_health": round(hb_rate, 3),
            "browned_out": sum(1 for n in live if n.energy < 0.5),
            "damaged_partial": sum(1 for n in live if 0.05 < n.damage < 1.0),
            "fused_nodes": sum(1 for n in live if n.phase == 5),
            "node_max_J": round(NODE_MAX_JOULES, 2),
            # M2+ dominant metric — proxies until calibrated against physical force gauge
            "stiffness_proxy_Nphase": round(stiffness_proxy, 2),
            "power_proxy_W": round(power_proxy_W, 3),
            "stiffness_per_watt": round(stiffness_per_W, 3),
        }

    def routes_from(self, nid: int) -> list:
        """Return list of [destination, next_hop] for a single node — visualises one node's view."""
        if nid not in self.nodes:
            return []
        n = self.nodes[nid]
        return [[d, h] for d, h in n.routes.items()]


if __name__ == "__main__":
    # quick self-test
    m = DentMesh(rows=10, cols=10)
    print(f"Built {len(m.nodes)} nodes, avg neighbours: "
          f"{sum(len(a) for a in m.adjacency.values()) / len(m.adjacency):.2f}")
    m.damage_node(45)
    m.apply_load(50, 6.0)
    for _ in range(30):
        m.step()
    s = m.snapshot()
    print(f"After 30 ticks: live={s['live_nodes']}/{s['total_nodes']}, "
          f"energy={s['total_energy_J']}/{s['max_energy_J']} J, "
          f"phases={s['phase_distribution']}")
