"""HTTP telemetry server and static web dashboard for the water-quality boat."""

import argparse
from collections import deque
import csv
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
import time
from typing import Any, Deque, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
DEFAULT_WAYPOINTS_CSV = os.path.join(REPO_ROOT, "simulation", "outputs", "waypoints.csv")
DEFAULT_SAMPLE_LOG = os.path.join(REPO_ROOT, "data", "sample_logs", "simulated_raw_log.csv")
LIVE_LOG_CSV = os.path.join(REPO_ROOT, "data", "sample_logs", "live_dashboard_log.csv")
PID_PLOT_SVG = os.path.join(REPO_ROOT, "simulation", "outputs", "pid_simulation.svg")
CLEANING_PLOT_SVG = os.path.join(REPO_ROOT, "data", "processing", "outputs", "cleaning_before_after.svg")

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".json": "application/json; charset=utf-8",
}


class TelemetryStore:
    """Thread-safe in-memory buffer + CSV persistence + optional demo replay."""

    def __init__(self, max_points: int = 500, persist_csv: Optional[str] = LIVE_LOG_CSV) -> None:
        self._lock = threading.Lock()
        self._readings: Deque[Dict[str, Any]] = deque(maxlen=max_points)
        self._waypoints: List[Dict[str, Any]] = self._load_waypoints()
        self._persist_csv = persist_csv
        self._replay_thread: Optional[threading.Thread] = None
        self._replay_stop = threading.Event()
        self._replay_running = False

    def _load_waypoints(self) -> List[Dict[str, Any]]:
        if not os.path.exists(DEFAULT_WAYPOINTS_CSV):
            return []
        wps: List[Dict[str, Any]] = []
        with open(DEFAULT_WAYPOINTS_CSV, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                wps.append(
                    {
                        "index": int(row["index"]),
                        "east_m": float(row["east_m"]),
                        "north_m": float(row["north_m"]),
                        "lat": float(row["lat"]),
                        "lon": float(row["lon"]),
                    }
                )
        return wps

    @staticmethod
    def _evaluate_alerts(entry: Dict[str, Any]) -> List[str]:
        alerts: List[str] = []
        ph = entry["ph"]
        turbidity = entry["turbidity"]
        tds = entry["tds"]
        if ph < 6.5 or ph > 8.5:
            alerts.append(f"pH out of normal range ({ph:.2f})")
        if turbidity > 30.0:
            alerts.append(f"High turbidity ({turbidity:.1f} NTU)")
        if tds > 350.0:
            alerts.append(f"Elevated TDS ({tds:.0f} ppm)")
        return alerts

    def add_reading(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        # Accept either lowercase ("ph", "tds") or CSV-style ("pH", "TDS") keys
        entry = {
            "time": str(payload.get("time", "")),
            "lat": float(payload["lat"]),
            "lon": float(payload["lon"]),
            "ph": float(payload.get("ph", payload.get("pH"))),
            "turbidity": float(payload["turbidity"]),
            "tds": float(payload.get("tds", payload.get("TDS"))),
            "temp": float(payload["temp"]),
            "heading": float(payload.get("heading", 0.0)),
            "target_heading": float(payload.get("target_heading", 0.0)),
            "waypoint_idx": int(payload.get("waypoint_idx", 0)),
            "received_at": time.time(),
        }
        entry["alerts"] = self._evaluate_alerts(entry)

        with self._lock:
            self._readings.append(entry)
            if self._persist_csv:
                self._append_csv(entry)
        return entry

    def _append_csv(self, entry: Dict[str, Any]) -> None:
        assert self._persist_csv is not None
        os.makedirs(os.path.dirname(os.path.abspath(self._persist_csv)), exist_ok=True)
        write_header = not os.path.exists(self._persist_csv) or os.path.getsize(self._persist_csv) == 0
        with open(self._persist_csv, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if write_header:
                w.writerow(["time", "lat", "lon", "pH", "turbidity", "TDS", "temp"])
            w.writerow(
                [
                    entry["time"],
                    f"{entry['lat']:.6f}",
                    f"{entry['lon']:.6f}",
                    f"{entry['ph']:.2f}",
                    f"{entry['turbidity']:.2f}",
                    f"{entry['tds']:.1f}",
                    f"{entry['temp']:.2f}",
                ]
            )

    def snapshot(self, limit: int = 200) -> Dict[str, Any]:
        with self._lock:
            items = list(self._readings)[-limit:]
            return {
                "count": len(self._readings),
                "replay_running": self._replay_running,
                "waypoints": self._waypoints,
                "readings": items,
                "latest": items[-1] if items else None,
            }

    def reset(self) -> None:
        self.stop_replay()
        with self._lock:
            self._readings.clear()

    def start_replay(self, interval_sec: float = 0.4) -> bool:
        if not os.path.exists(DEFAULT_SAMPLE_LOG):
            return False
        self.stop_replay()
        self._replay_stop.clear()
        self._replay_running = True

        def _worker() -> None:
            with open(DEFAULT_SAMPLE_LOG, "r", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            prev_lat, prev_lon = None, None
            for row in rows:
                if self._replay_stop.is_set():
                    break
                lat = float(row["lat"])
                lon = float(row["lon"])
                heading = 90.0
                if prev_lat is not None and prev_lon is not None:
                    import math

                    d_n = lat - prev_lat
                    d_e = (lon - prev_lon) * math.cos(math.radians(lat))
                    if abs(d_n) > 1e-9 or abs(d_e) > 1e-9:
                        heading = math.degrees(math.atan2(d_e, d_n)) % 360.0
                prev_lat, prev_lon = lat, lon
                self.add_reading(
                    {
                        "time": row["time"],
                        "lat": lat,
                        "lon": lon,
                        "ph": float(row["pH"]),
                        "turbidity": float(row["turbidity"]),
                        "tds": float(row["TDS"]),
                        "temp": float(row["temp"]),
                        "heading": round(heading, 1),
                    }
                )
                if self._replay_stop.wait(interval_sec):
                    break
            with self._lock:
                self._replay_running = False

        self._replay_thread = threading.Thread(target=_worker, daemon=True)
        self._replay_thread.start()
        return True

    def stop_replay(self) -> None:
        self._replay_stop.set()
        if self._replay_thread and self._replay_thread.is_alive():
            self._replay_thread.join(timeout=1.5)
        with self._lock:
            self._replay_running = False


def make_handler(store: TelemetryStore):
    class DashboardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            # Keep server stdout concise
            return

        def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, path: str) -> None:
            if not os.path.isfile(path):
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            ext = os.path.splitext(path)[1].lower()
            ctype = MIME_TYPES.get(ext, "application/octet-stream")
            with open(path, "rb") as f:
                content = f.read()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            route = parsed.path

            if route == "/api/readings":
                qs = parse_qs(parsed.query)
                limit = int(qs.get("limit", ["200"])[0])
                self._send_json(store.snapshot(limit=limit))
                return
            if route == "/api/plots/pid.svg":
                self._send_file(PID_PLOT_SVG)
                return
            if route == "/api/plots/cleaning.svg":
                self._send_file(CLEANING_PLOT_SVG)
                return

            if route == "/" or route == "/index.html":
                self._send_file(os.path.join(STATIC_DIR, "index.html"))
                return

            rel = route.lstrip("/")
            candidate = os.path.normpath(os.path.join(STATIC_DIR, rel))
            if candidate.startswith(STATIC_DIR):
                self._send_file(candidate)
            else:
                self.send_error(HTTPStatus.FORBIDDEN)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            route = parsed.path

            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length) if length > 0 else b"{}"

            if route == "/api/readings":
                try:
                    payload = json.loads(raw_body.decode("utf-8"))
                    entry = store.add_reading(payload)
                    self._send_json({"status": "ok", "reading": entry}, status=HTTPStatus.CREATED)
                except (ValueError, KeyError, json.JSONDecodeError) as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            if route == "/api/replay/start":
                try:
                    body = json.loads(raw_body.decode("utf-8")) if raw_body else {}
                    interval = float(body.get("interval_sec", 0.35))
                except ValueError:
                    interval = 0.35
                started = store.start_replay(interval_sec=max(0.05, interval))
                self._send_json({"started": started})
                return

            if route == "/api/replay/stop":
                store.stop_replay()
                self._send_json({"stopped": True})
                return

            if route == "/api/reset":
                store.reset()
                self._send_json({"reset": True})
                return

            self.send_error(HTTPStatus.NOT_FOUND)

    return DashboardHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Water Quality Boat Dashboard server.")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default 8080)")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Automatically start replaying simulated survey log on startup",
    )
    args = parser.parse_args()

    store = TelemetryStore()
    if args.demo:
        store.start_replay(interval_sec=0.35)

    server = ThreadingHTTPServer((args.host, args.port), make_handler(store))
    print(f"Dashboard running at http://localhost:{args.port}")
    print(f"ESP32 HTTP POST endpoint: http://<YOUR_PC_IP>:{args.port}/api/readings")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down dashboard server...")
        store.stop_replay()
        server.server_close()


if __name__ == "__main__":
    main()
