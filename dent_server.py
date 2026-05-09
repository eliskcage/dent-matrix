"""
Dent Matrix HTTP server.

Runs the DentMesh in a background thread at TICK_HZ.
Exposes:
  GET  /api/dent/state           — current snapshot (JSON)
  POST /api/dent/damage/{id}     — damage a node
  POST /api/dent/heal/{id}       — heal a node
  POST /api/dent/load/{id}       — apply load (?n=newtons)
  POST /api/dent/clear-loads     — clear all loads
  POST /api/dent/recharge        — top up all live nodes

No external deps — uses stdlib http.server. Port 8767 by default.
"""
from __future__ import annotations
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from dent_mesh import DentMesh, TICK_HZ, DT

PORT = 8767
mesh = DentMesh(rows=10, cols=10)
mesh_lock = threading.Lock()


def physics_loop() -> None:
    """Run the mesh forever at TICK_HZ."""
    next_t = time.time()
    while True:
        with mesh_lock:
            mesh.step()
        next_t += DT
        sleep_for = next_t - time.time()
        if sleep_for > 0:
            time.sleep(sleep_for)
        else:
            # we're behind — reset clock
            next_t = time.time()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return  # silence stderr

    def _send(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Dent-Schema-Version", "v1")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self._send(200, {"ok": True})

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/dent/state":
            with mesh_lock:
                snap = mesh.snapshot()
            self._send(200, snap)
            return
        if url.path == "/api/dent/health":
            self._send(200, {"ok": True, "tick": mesh.tick_count})
            return
        if url.path == "/api/dent/telemetry":
            with mesh_lock:
                tel = mesh.telemetry()
            self._send(200, tel)
            return
        if url.path.startswith("/api/dent/routes/"):
            try:
                nid = int(url.path.split("/")[-1])
            except ValueError:
                self._send(400, {"error": "bad id"})
                return
            with mesh_lock:
                rt = mesh.routes_from(nid)
            self._send(200, {"node": nid, "routes": rt})
            return
        self._send(404, {"error": "not found", "path": url.path})

    def do_POST(self):
        url = urlparse(self.path)
        parts = url.path.strip("/").split("/")
        # /api/dent/<action>[/<id>]
        if len(parts) < 3 or parts[0] != "api" or parts[1] != "dent":
            self._send(404, {"error": "not found"})
            return
        action = parts[2]
        nid: int | None = None
        if len(parts) >= 4:
            try:
                nid = int(parts[3])
            except ValueError:
                self._send(400, {"error": "bad id"})
                return
        qs = parse_qs(url.query)
        with mesh_lock:
            if action == "damage" and nid is not None:
                ok = mesh.damage_node(nid)
                self._send(200, {"ok": ok, "node": nid})
            elif action == "heal" and nid is not None:
                ok = mesh.heal_node(nid)
                self._send(200, {"ok": ok, "node": nid})
            elif action == "load" and nid is not None:
                try:
                    n_force = float(qs.get("n", ["0"])[0])
                except ValueError:
                    n_force = 0.0
                ok = mesh.apply_load(nid, n_force)
                self._send(200, {"ok": ok, "node": nid, "load_N": n_force})
            elif action == "clear-loads":
                mesh.clear_loads()
                self._send(200, {"ok": True})
            elif action == "recharge":
                mesh.recharge_all()
                self._send(200, {"ok": True})
            else:
                self._send(400, {"error": "unknown action", "action": action})


def main() -> None:
    threading.Thread(target=physics_loop, daemon=True).start()
    print(f"Dent Matrix server on http://0.0.0.0:{PORT}")
    print(f"  Mesh: {len(mesh.nodes)} nodes, ~{TICK_HZ}Hz physics")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("shutting down...")


if __name__ == "__main__":
    main()
