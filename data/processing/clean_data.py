"""Data cleaning pipeline for water-quality CSV logs.

Performs:
1. Hampel filter (rolling median + MAD) spike detection and replacement.
2. Centered moving-average smoothing.
3. Export of cleaned CSV and 2x2 before/after comparison plots (SVG + PNG).
"""

import argparse
import csv
from dataclasses import dataclass
import os
import statistics
import sys
from typing import Dict, List, Sequence, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO_ROOT, "simulation"))

from plotting import PanelSpec, Series, render_panels  # noqa: E402

SENSOR_SPECS: Dict[str, Tuple[str, float]] = {
    # column_name: (display_unit, minimum_mad_floor)
    "pH": ("pH", 0.05),
    "turbidity": ("NTU", 1.0),
    "TDS": ("ppm", 4.0),
    "temp": ("deg C", 0.12),
}


@dataclass
class CleaningStats:
    sensor: str
    total_samples: int
    spikes_removed: int
    raw_diff_std: float
    clean_diff_std: float


def remove_spikes_hampel(
    values: Sequence[float],
    half_window: int = 4,
    n_sigma: float = 3.0,
    min_mad: float = 0.05,
) -> Tuple[List[float], List[int]]:
    """Detect and replace transient spikes using a rolling Hampel (median/MAD) filter."""
    n = len(values)
    despiked = list(values)
    spike_indices: List[int] = []

    for i in range(n):
        lo = max(0, i - half_window)
        hi = min(n, i + half_window + 1)
        window = values[lo:hi]
        med = statistics.median(window)
        abs_devs = [abs(v - med) for v in window]
        mad = max(min_mad, statistics.median(abs_devs))
        sigma_est = 1.4826 * mad
        if abs(values[i] - med) > n_sigma * sigma_est:
            despiked[i] = med
            spike_indices.append(i)

    return despiked, spike_indices


def smooth_moving_average(values: Sequence[float], window: int = 5) -> List[float]:
    """Centered moving average with edge clamping."""
    if window <= 1 or not values:
        return list(values)
    half = window // 2
    n = len(values)
    smoothed: List[float] = []
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        seg = values[lo:hi]
        smoothed.append(sum(seg) / len(seg))
    return smoothed


def _first_diff_std(values: Sequence[float]) -> float:
    if len(values) < 3:
        return 0.0
    diffs = [values[i + 1] - values[i] for i in range(len(values) - 1)]
    return statistics.pstdev(diffs)


def clean_csv_log(
    input_csv: str,
    output_csv: str,
    plot_dir: str,
    half_window: int = 4,
    n_sigma: float = 3.0,
    smooth_window: int = 5,
) -> List[CleaningStats]:
    """Read raw CSV log, clean all sensors, write cleaned CSV, and render plots."""
    with open(input_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        raise ValueError(f"No data rows found in {input_csv}")

    raw_series: Dict[str, List[float]] = {
        col: [float(r[col]) for r in rows] for col in SENSOR_SPECS
    }
    cleaned_series: Dict[str, List[float]] = {}
    stats: List[CleaningStats] = []

    for col, (_, min_mad) in SENSOR_SPECS.items():
        raw_vals = raw_series[col]
        despiked, spike_idxs = remove_spikes_hampel(
            raw_vals, half_window=half_window, n_sigma=n_sigma, min_mad=min_mad
        )
        smoothed = smooth_moving_average(despiked, window=smooth_window)
        cleaned_series[col] = smoothed
        stats.append(
            CleaningStats(
                sensor=col,
                total_samples=len(raw_vals),
                spikes_removed=len(spike_idxs),
                raw_diff_std=round(_first_diff_std(raw_vals), 4),
                clean_diff_std=round(_first_diff_std(smoothed), 4),
            )
        )

    os.makedirs(os.path.dirname(os.path.abspath(output_csv)), exist_ok=True)
    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "lat", "lon", "pH", "turbidity", "TDS", "temp"])
        for i, row in enumerate(rows):
            writer.writerow(
                [
                    row["time"],
                    row["lat"],
                    row["lon"],
                    f"{cleaned_series['pH'][i]:.2f}",
                    f"{cleaned_series['turbidity'][i]:.2f}",
                    f"{cleaned_series['TDS'][i]:.1f}",
                    f"{cleaned_series['temp'][i]:.2f}",
                ]
            )

    sample_idx = list(range(len(rows)))
    panels: List[PanelSpec] = []
    for col, (unit, _) in SENSOR_SPECS.items():
        panels.append(
            PanelSpec(
                title=f"{col} — Raw vs Cleaned",
                x_label="Sample Index (1 Hz)",
                y_label=f"{col} ({unit})",
                series=[
                    Series(
                        label="Raw (with spikes & noise)",
                        x=sample_idx,
                        y=raw_series[col],
                        color="#94a3b8",
                        stroke_width=1.5,
                    ),
                    Series(
                        label="Cleaned (despiked + smoothed)",
                        x=sample_idx,
                        y=cleaned_series[col],
                        color="#0f766e",
                        stroke_width=2.2,
                    ),
                ],
            )
        )

    os.makedirs(plot_dir, exist_ok=True)
    render_panels(
        panels,
        svg_path=os.path.join(plot_dir, "cleaning_before_after.svg"),
        png_path=os.path.join(plot_dir, "cleaning_before_after.png"),
        suptitle="Water Quality Log Data Cleaning (Before vs After)",
        cols=2,
        panel_w=580,
        panel_h=380,
    )
    return stats


def main() -> None:
    default_in = os.path.join(REPO_ROOT, "data", "sample_logs", "simulated_raw_log.csv")
    default_out = os.path.join(REPO_ROOT, "data", "sample_logs", "cleaned_log.csv")
    default_plots = os.path.join(REPO_ROOT, "data", "processing", "outputs")

    parser = argparse.ArgumentParser(description="Clean simulated water-quality CSV logs.")
    parser.add_argument("--input", default=default_in, help="Path to raw CSV log")
    parser.add_argument("--output", default=default_out, help="Path to write cleaned CSV log")
    parser.add_argument("--plot-dir", default=default_plots, help="Directory for before/after plots")
    args = parser.parse_args()

    stats = clean_csv_log(args.input, args.output, args.plot_dir)
    print(f"Cleaned {args.input} -> {args.output}")
    for s in stats:
        print(
            f"  {s.sensor:10s} | samples={s.total_samples:3d} | spikes_removed={s.spikes_removed:2d} "
            f"| step_std: {s.raw_diff_std:.3f} -> {s.clean_diff_std:.3f}"
        )
    print(f"Before/after plots saved to {args.plot_dir}")


if __name__ == "__main__":
    main()
