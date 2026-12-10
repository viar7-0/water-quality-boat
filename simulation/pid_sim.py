"""PID heading controller & waypoint-following simulation for the survey boat."""

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
import os
import random
from typing import List, Tuple

from plotting import PanelSpec, Series, render_panels
from waypoints import Waypoint, generate_zigzag_waypoints, local_meters_to_latlon


def wrap_angle_deg(target_deg: float, current_deg: float) -> float:
    """Return shortest signed angle from current_deg to target_deg in [-180, 180]."""
    return (target_deg - current_deg + 540.0) % 360.0 - 180.0


class PIDController:
    """Discrete PID heading controller with integral anti-windup."""

    def __init__(
        self,
        kp: float = 2.2,
        ki: float = 0.08,
        kd: float = 0.55,
        integral_limit: float = 40.0,
        output_limit: float = 1.0,
    ) -> None:
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.integral_limit = integral_limit
        self.output_limit = output_limit
        self.integral = 0.0
        self.prev_error = 0.0

    def update(self, error_deg: float, dt: float) -> float:
        if dt <= 0.0:
            return 0.0
        self.integral = max(
            -self.integral_limit, min(self.integral_limit, self.integral + error_deg * dt)
        )
        derivative = (error_deg - self.prev_error) / dt
        self.prev_error = error_deg
        raw = (
            self.kp * (error_deg / 90.0)
            + self.ki * (self.integral / 90.0)
            + self.kd * (derivative / 90.0)
        )
        return max(-self.output_limit, min(self.output_limit, raw))


@dataclass
class SimStep:
    t_sec: float
    timestamp: str
    east_m: float
    north_m: float
    lat: float
    lon: float
    heading_deg: float
    target_heading_deg: float
    heading_error_deg: float
    cross_track_error_m: float
    waypoint_idx: int


def point_to_segment_distance(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    """Perpendicular distance from (px, py) to line segment AB."""
    abx, aby = bx - ax, by - ay
    len_sq = abx * abx + aby * aby
    if len_sq < 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / len_sq))
    proj_x = ax + t * abx
    proj_y = ay + t * aby
    return math.hypot(px - proj_x, py - proj_y)


def run_simulation(
    waypoints: List[Waypoint],
    origin_lat: float = 12.971600,
    origin_lon: float = 77.594600,
    dt: float = 0.2,
    cruise_speed_mps: float = 1.6,
    acceptance_radius_m: float = 2.5,
    max_time_sec: float = 400.0,
    wind_east_mps: float = 0.08,
    wind_north_mps: float = -0.05,
) -> List[SimStep]:
    """Simulate the boat tracking `waypoints` using a PID heading controller."""
    if len(waypoints) < 2:
        raise ValueError("Need at least 2 waypoints")

    # Start slightly off-course and rotated so initial PID convergence is visible
    east = waypoints[0].east_m - 2.0
    north = waypoints[0].north_m - 3.0
    heading_deg = 25.0  # North=0, East=90
    angular_vel_dps = 0.0

    pid = PIDController(kp=2.4, ki=0.10, kd=0.65)
    target_idx = 1
    prev_wp = waypoints[0]

    start_dt = datetime(2026, 12, 8, 10, 0, 0, tzinfo=timezone.utc)
    steps: List[SimStep] = []
    t = 0.0

    while t <= max_time_sec and target_idx < len(waypoints):
        target_wp = waypoints[target_idx]
        d_east = target_wp.east_m - east
        d_north = target_wp.north_m - north
        dist = math.hypot(d_east, d_north)

        if dist < acceptance_radius_m:
            prev_wp = target_wp
            target_idx += 1
            if target_idx >= len(waypoints):
                break
            target_wp = waypoints[target_idx]
            d_east = target_wp.east_m - east
            d_north = target_wp.north_m - north

        target_heading = math.degrees(math.atan2(d_east, d_north)) % 360.0
        heading_err = wrap_angle_deg(target_heading, heading_deg)
        steer = pid.update(heading_err, dt)

        # First-order yaw dynamics (max turn rate ~55 deg/s with hydrodynamic damping)
        desired_yaw_rate = steer * 55.0
        angular_vel_dps += (desired_yaw_rate - angular_vel_dps) * min(1.0, dt * 3.5)
        heading_deg = (heading_deg + angular_vel_dps * dt) % 360.0

        # Advance position with forward thrust + slight wind/current drift
        rad = math.radians(heading_deg)
        vx = cruise_speed_mps * math.sin(rad) + wind_east_mps
        vy = cruise_speed_mps * math.cos(rad) + wind_north_mps
        east += vx * dt
        north += vy * dt

        xte = point_to_segment_distance(
            east, north, prev_wp.east_m, prev_wp.north_m, target_wp.east_m, target_wp.north_m
        )
        lat, lon = local_meters_to_latlon(origin_lat, origin_lon, east, north)
        ts = (start_dt + timedelta(seconds=t)).strftime("%Y-%m-%dT%H:%M:%SZ")

        steps.append(
            SimStep(
                t_sec=round(t, 2),
                timestamp=ts,
                east_m=round(east, 3),
                north_m=round(north, 3),
                lat=round(lat, 7),
                lon=round(lon, 7),
                heading_deg=round(heading_deg, 2),
                target_heading_deg=round(target_heading, 2),
                heading_error_deg=round(heading_err, 2),
                cross_track_error_m=round(xte, 3),
                waypoint_idx=target_idx,
            )
        )
        t += dt

    return steps


def export_simulation_artifacts(
    waypoints: List[Waypoint],
    steps: List[SimStep],
    out_dir: str,
    sample_log_path: str,
) -> None:
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(sample_log_path)), exist_ok=True)

    # 1. Save waypoints CSV
    with open(os.path.join(out_dir, "waypoints.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["index", "east_m", "north_m", "lat", "lon"])
        for wp in waypoints:
            w.writerow([wp.index, wp.east_m, wp.north_m, wp.lat, wp.lon])

    # 2. Save PID trajectory CSV
    with open(os.path.join(out_dir, "trajectory.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "t_sec",
                "time",
                "east_m",
                "north_m",
                "lat",
                "lon",
                "heading_deg",
                "target_heading_deg",
                "heading_error_deg",
                "cross_track_error_m",
                "waypoint_idx",
            ]
        )
        for s in steps:
            w.writerow(
                [
                    s.t_sec,
                    s.timestamp,
                    s.east_m,
                    s.north_m,
                    s.lat,
                    s.lon,
                    s.heading_deg,
                    s.target_heading_deg,
                    s.heading_error_deg,
                    s.cross_track_error_m,
                    s.waypoint_idx,
                ]
            )

    # 3. Generate simulated raw water-quality CSV log at 1 Hz (every 5th step for dt=0.2s)
    rng = random.Random(42)
    with open(sample_log_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time", "lat", "lon", "pH", "turbidity", "TDS", "temp"])
        for idx, s in enumerate(steps[::5]):
            # Localized pollution hotspot near (east=55..75, north=35..55)
            dist_hotspot = math.hypot(s.east_m - 65.0, s.north_m - 42.0)
            hotspot_factor = math.exp(-(dist_hotspot ** 2) / (2.0 * 18.0 ** 2))

            ph = 7.3 - 0.55 * hotspot_factor + rng.gauss(0.0, 0.06)
            turbidity = 12.0 + 22.0 * hotspot_factor + rng.gauss(0.0, 1.1)
            tds = 230.0 + 130.0 * hotspot_factor + rng.gauss(0.0, 5.0)
            temp = 24.5 + 0.6 * math.sin(idx * 0.03) + rng.gauss(0.0, 0.12)

            # Inject occasional sensor spikes (~5% rate)
            if rng.random() < 0.05:
                ph += rng.choice([-1.8, 1.9])
            if rng.random() < 0.06:
                turbidity += rng.uniform(45.0, 85.0)
            if rng.random() < 0.05:
                tds += rng.uniform(160.0, 290.0)
            if rng.random() < 0.03:
                temp += rng.choice([-4.5, 5.5])

            w.writerow(
                [
                    s.timestamp,
                    f"{s.lat:.6f}",
                    f"{s.lon:.6f}",
                    f"{max(0.0, min(14.0, ph)):.2f}",
                    f"{max(0.0, turbidity):.2f}",
                    f"{max(0.0, tds):.1f}",
                    f"{temp:.2f}",
                ]
            )

    # 4. Render path + PID error plots (SVG + PNG)
    panels = [
        PanelSpec(
            title="Zigzag Survey Path vs PID-Controlled Boat",
            x_label="East (m)",
            y_label="North (m)",
            equal_aspect=True,
            series=[
                Series(
                    label="Planned Zigzag Waypoints",
                    x=[wp.east_m for wp in waypoints],
                    y=[wp.north_m for wp in waypoints],
                    color="#0284c7",
                    stroke_width=2.0,
                    dashed=True,
                    markers=True,
                ),
                Series(
                    label="Simulated Boat Track",
                    x=[s.east_m for s in steps],
                    y=[s.north_m for s in steps],
                    color="#0f766e",
                    stroke_width=2.2,
                ),
            ],
        ),
        PanelSpec(
            title="PID Heading Error Over Time",
            x_label="Time (s)",
            y_label="Heading Error (deg)",
            hlines=[(0.0, "#94a3b8")],
            series=[
                Series(
                    label="Heading Error (deg)",
                    x=[s.t_sec for s in steps],
                    y=[s.heading_error_deg for s in steps],
                    color="#dc2626",
                    stroke_width=1.8,
                ),
            ],
        ),
        PanelSpec(
            title="Cross-Track Error Over Time",
            x_label="Time (s)",
            y_label="Cross-Track Error (m)",
            hlines=[(0.0, "#94a3b8")],
            series=[
                Series(
                    label="Cross-Track Error (m)",
                    x=[s.t_sec for s in steps],
                    y=[s.cross_track_error_m for s in steps],
                    color="#d97706",
                    stroke_width=1.8,
                ),
            ],
        ),
    ]
    render_panels(
        panels,
        svg_path=os.path.join(out_dir, "pid_simulation.svg"),
        png_path=os.path.join(out_dir, "pid_simulation.png"),
        suptitle="Waypoint Navigation & PID Heading Control Simulation",
        cols=3,
        panel_w=460,
        panel_h=380,
    )


def main() -> None:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(repo_root, "simulation", "outputs")
    sample_log = os.path.join(repo_root, "data", "sample_logs", "simulated_raw_log.csv")

    waypoints = generate_zigzag_waypoints(
        origin_lat=12.971600,
        origin_lon=77.594600,
        width_m=100.0,
        height_m=80.0,
        lane_spacing_m=20.0,
    )
    steps = run_simulation(waypoints)
    export_simulation_artifacts(waypoints, steps, out_dir, sample_log)

    abs_heading_err = [abs(s.heading_error_deg) for s in steps]
    mean_xte = sum(s.cross_track_error_m for s in steps) / len(steps)
    rmse_heading = math.sqrt(sum(e * e for e in abs_heading_err) / len(abs_heading_err))
    print(f"Simulated {len(steps)} steps ({steps[-1].t_sec:.1f}s) across {len(waypoints)} waypoints.")
    print(f"Heading RMSE: {rmse_heading:.2f} deg | Mean cross-track error: {mean_xte:.2f} m")
    print(f"Outputs written to {out_dir} and {sample_log}")


if __name__ == "__main__":
    main()
