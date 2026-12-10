"""End-to-end test suite for simulation, data cleaning, and dashboard API."""

from http.server import ThreadingHTTPServer
import json
import os
import sys
import tempfile
import threading
import unittest
from urllib import request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "simulation"))
sys.path.insert(0, os.path.join(REPO_ROOT, "data", "processing"))
sys.path.insert(0, os.path.join(REPO_ROOT, "dashboard"))

from waypoints import generate_zigzag_waypoints, latlon_to_local_meters  # noqa: E402
from pid_sim import run_simulation, wrap_angle_deg  # noqa: E402
from clean_data import clean_csv_log, remove_spikes_hampel, smooth_moving_average  # noqa: E402
from server import TelemetryStore, make_handler  # noqa: E402


class TestWaypointsAndPid(unittest.TestCase):
    def test_zigzag_waypoints_alternate_east_west(self):
        wps = generate_zigzag_waypoints(width_m=60.0, height_m=40.0, lane_spacing_m=20.0)
        # 3 lanes (0, 20, 40) * 2 endpoints = 6 waypoints
        self.assertEqual(len(wps), 6)
        self.assertEqual(wps[0].east_m, 0.0)
        self.assertEqual(wps[1].east_m, 60.0)
        self.assertEqual(wps[2].east_m, 60.0)
        self.assertEqual(wps[3].east_m, 0.0)

        east, north = latlon_to_local_meters(12.971600, 77.594600, wps[1].lat, wps[1].lon)
        self.assertAlmostEqual(east, 60.0, places=1)
        self.assertAlmostEqual(north, 0.0, places=1)

    def test_angle_wrapping_and_pid_simulation_completes(self):
        self.assertAlmostEqual(wrap_angle_deg(10.0, 350.0), 20.0)
        self.assertAlmostEqual(wrap_angle_deg(350.0, 10.0), -20.0)

        wps = generate_zigzag_waypoints(width_m=60.0, height_m=40.0, lane_spacing_m=20.0)
        steps = run_simulation(wps, max_time_sec=300.0)
        self.assertGreater(len(steps), 100)
        mean_xte = sum(s.cross_track_error_m for s in steps) / len(steps)
        self.assertLess(mean_xte, 3.0)


class TestDataCleaning(unittest.TestCase):
    def test_hampel_removes_injected_spikes(self):
        series = [7.2, 7.22, 7.18, 7.21, 11.5, 7.19, 7.23, 7.2, 4.1, 7.21, 7.19]
        despiked, spikes = remove_spikes_hampel(series, half_window=3, n_sigma=3.0, min_mad=0.05)
        self.assertEqual(spikes, [4, 8])
        self.assertLess(abs(despiked[4] - 7.2), 0.1)
        self.assertLess(abs(despiked[8] - 7.2), 0.1)

        smoothed = smooth_moving_average(despiked, window=3)
        self.assertEqual(len(smoothed), len(series))

    def test_clean_csv_pipeline_outputs_files(self):
        raw_csv = os.path.join(REPO_ROOT, "data", "sample_logs", "simulated_raw_log.csv")
        with tempfile.TemporaryDirectory() as tmpdir:
            out_csv = os.path.join(tmpdir, "cleaned.csv")
            stats = clean_csv_log(raw_csv, out_csv, tmpdir)
            self.assertEqual(len(stats), 4)
            self.assertTrue(os.path.exists(out_csv))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "cleaning_before_after.svg")))
            for s in stats:
                self.assertLess(s.clean_diff_std, s.raw_diff_std)


class TestDashboardServer(unittest.TestCase):
    def test_http_post_and_get_readings(self):
        store = TelemetryStore(persist_csv=None)
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store))
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            payload = json.dumps(
                {
                    "time": "2026-12-08T10:00:01Z",
                    "lat": 12.9716,
                    "lon": 77.5946,
                    "ph": 7.25,
                    "turbidity": 34.5,
                    "tds": 240.0,
                    "temp": 24.8,
                    "heading": 90.0,
                }
            ).encode("utf-8")
            req = request.Request(
                f"http://127.0.0.1:{port}/api/readings",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with request.urlopen(req, timeout=3.0) as resp:
                self.assertEqual(resp.status, 201)

            with request.urlopen(f"http://127.0.0.1:{port}/api/readings", timeout=3.0) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data["count"], 1)
                self.assertEqual(data["latest"]["ph"], 7.25)
                self.assertIn("High turbidity (34.5 NTU)", data["latest"]["alerts"])

            with request.urlopen(f"http://127.0.0.1:{port}/", timeout=3.0) as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("Water Quality Monitoring Boat", html)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
