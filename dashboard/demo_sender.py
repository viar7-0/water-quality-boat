"""CLI script that simulates the ESP32 posting readings over HTTP to the dashboard."""

import argparse
import csv
import json
import math
import os
import time
from urllib import request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_LOG = os.path.join(REPO_ROOT, "data", "sample_logs", "simulated_raw_log.csv")


def stream_csv_to_dashboard(csv_path: str, url: str, interval_sec: float) -> None:
    with open(csv_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    prev_lat, prev_lon = None, None
    print(f"Streaming {len(rows)} readings from {csv_path} -> {url}")
    for idx, row in enumerate(rows, start=1):
        lat = float(row["lat"])
        lon = float(row["lon"])
        heading = 90.0
        if prev_lat is not None and prev_lon is not None:
            d_n = lat - prev_lat
            d_e = (lon - prev_lon) * math.cos(math.radians(lat))
            if abs(d_n) > 1e-9 or abs(d_e) > 1e-9:
                heading = math.degrees(math.atan2(d_e, d_n)) % 360.0
        prev_lat, prev_lon = lat, lon

        payload = {
            "time": row["time"],
            "lat": lat,
            "lon": lon,
            "ph": float(row["pH"]),
            "turbidity": float(row["turbidity"]),
            "tds": float(row["TDS"]),
            "temp": float(row["temp"]),
            "heading": round(heading, 1),
        }
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        with request.urlopen(req, timeout=3.0) as resp:
            if resp.status not in (200, 201):
                print(f"[{idx}] Unexpected HTTP {resp.status}")
        print(
            f"[{idx:03d}/{len(rows)}] {row['time']} ({lat:.6f}, {lon:.6f}) "
            f"pH={payload['ph']:.2f} turb={payload['turbidity']:.1f} "
            f"TDS={payload['tds']:.0f} temp={payload['temp']:.1f}"
        )
        time.sleep(interval_sec)


def main() -> None:
    parser = argparse.ArgumentParser(description="Stream simulated ESP32 telemetry over HTTP.")
    parser.add_argument("--csv", default=DEFAULT_LOG, help="CSV log to stream")
    parser.add_argument("--url", default="http://localhost:8080/api/readings", help="Dashboard POST URL")
    parser.add_argument("--interval", type=float, default=0.4, help="Seconds between readings")
    args = parser.parse_args()
    stream_csv_to_dashboard(args.csv, args.url, args.interval)


if __name__ == "__main__":
    main()
