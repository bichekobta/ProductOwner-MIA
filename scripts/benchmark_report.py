#!/usr/bin/env python3
"""Generate a Markdown report from pytest-benchmark JSON output."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def load_results(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def format_seconds(value: float) -> str:
    if value >= 1:
        return f"{value:.3f}s"
    if value >= 0.001:
        return f"{value * 1000:.3f}ms"
    return f"{value * 1_000_000:.3f}us"


def build_table(benchmarks: List[Dict[str, Any]]) -> List[str]:
    lines = [
        "| Benchmark | Mean | Min | Max | Stddev | Rounds | Iterations |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in benchmarks:
        stats = entry.get("stats", {})
        lines.append(
            "| {name} | {mean} | {min} | {max} | {stddev} | {rounds} | {iterations} |".format(
                name=entry.get("name", "unknown"),
                mean=format_seconds(stats.get("mean", 0.0)),
                min=format_seconds(stats.get("min", 0.0)),
                max=format_seconds(stats.get("max", 0.0)),
                stddev=format_seconds(stats.get("stddev", 0.0)),
                rounds=stats.get("rounds", 0),
                iterations=stats.get("iterations", 0),
            )
        )
    return lines


def write_report(results: Dict[str, Any], output_path: Path) -> None:
    benchmarks = results.get("benchmarks", [])
    benchmarks_sorted = sorted(
        benchmarks, key=lambda item: item.get("stats", {}).get("mean", 0.0)
    )

    metadata = results.get("machine_info", {})
    python_info = results.get("python", {})

    lines = [
        "# Developer-Agent Benchmark Report",
        "",
        "## Environment",
        "",
        f"- Platform: {metadata.get('system', 'unknown')} {metadata.get('release', '')}",
        f"- CPU: {metadata.get('machine', 'unknown')}",
        f"- Python: {python_info.get('version', 'unknown')}",
        f"- CPU Count: {metadata.get('cpu', {}).get('count', 'unknown')}",
        "",
        "## Results (sorted by mean)",
        "",
    ]

    if benchmarks_sorted:
        lines.extend(build_table(benchmarks_sorted))
    else:
        lines.append("No benchmark results found in the input file.")

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Path to benchmark JSON file")
    parser.add_argument("--output", required=True, help="Path to output Markdown file")
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    results = load_results(input_path)
    write_report(results, output_path)


if __name__ == "__main__":
    main()
