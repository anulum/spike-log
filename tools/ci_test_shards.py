# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Plan, verify and time the duration-balanced CI test shards.

Every test module under ``tests/`` runs in exactly one shard. Measured durations
only order the assignment; they never add, drop or select a module.

One plan is built per CI run from one timing snapshot and handed to every shard:

- without a snapshot the plan is a deterministic round robin over the sorted
  module list (the cold plan);
- with one, the longest module goes first to the least-loaded shard; a module
  the snapshot does not know weighs the median, and a module that no longer
  exists is ignored.

The plan warns when the suite outgrows its shards: it names the projected longest
shard when it exceeds the target duration, the shard count that would meet it, and
every module whose own duration exceeds the target.

Commands
--------
``plan``
    Write the inventory, one module list per shard, the snapshot used and a summary,
    then verify that plan.
``verify``
    Require exactly the planned shards, nonempty, disjoint and covering the current
    inventory.
``verify-matrix``
    Require the workflow job's ``shard`` matrix to be exactly ``0 .. count - 1``.
``record``
    Require every shard to have run exactly its planned modules, then fold the
    measured module durations into the next timing snapshot.
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import statistics
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

SCHEMA = "spike_log.ci-test-timings.v1"
"""Schema identifier of the timing snapshot."""

REPORT_SCHEMA = "spike_log.ci-shard-report.v1"
"""Schema identifier of one shard's executed modules and their durations."""

MAXIMUM_SHARDS = 32
"""Largest shard count a plan accepts."""

DEFAULT_TARGET_SECONDS = 600.0
"""Projected shard test time above which a plan warns that it needs more shards."""

DEFAULT_SMOOTHING = 0.5
"""Weight of a new measurement against the previous value of the same module."""


def discover(root: Path) -> list[str]:
    """Return every test module under ``tests/``, sorted.

    Parameters
    ----------
    root : Path
        Repository root holding the ``tests`` directory.

    Returns
    -------
    list[str]
        Repository-relative POSIX paths of the ``test_*.py`` modules.
    """
    return sorted(
        path.relative_to(root).as_posix()
        for path in (root / "tests").rglob("test_*.py")
        if path.is_file()
    )


def _positive_seconds(name: str, value: object) -> float:
    """Return ``value`` as seconds when it is a positive finite number.

    Parameters
    ----------
    name : str
        Module the value belongs to, named in the refusal.
    value : object
        Candidate duration.

    Returns
    -------
    float
        The duration in seconds.

    Raises
    ------
    ValueError
        If the value is not a positive finite number.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"duration of {name!r} must be positive finite seconds")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"duration of {name!r} must be positive finite seconds")
    return float(value)


def read_timings(path: Path | None) -> dict[str, float]:
    """Read the timing snapshot; a missing file is a cold run.

    Parameters
    ----------
    path : Path | None
        Snapshot file, or None.

    Returns
    -------
    dict[str, float]
        Positive finite seconds per module path.

    Raises
    ------
    ValueError
        If the snapshot is malformed or holds a value that is not a positive finite number.
    """
    if path is None or not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError("unsupported test timing snapshot")
    durations = data.get("durations")
    if not isinstance(durations, dict):
        raise ValueError("snapshot durations must be an object")
    return {str(name): _positive_seconds(str(name), value) for name, value in durations.items()}


def partition(modules: list[str], count: int, timings: dict[str, float]) -> list[list[str]]:
    """Assign every module once, longest first, to the least-loaded shard.

    Parameters
    ----------
    modules : list[str]
        Complete unique discovery list.
    count : int
        Number of nonempty shards.
    timings : dict[str, float]
        Historical durations; a module they do not hold weighs their median.

    Returns
    -------
    list[list[str]]
        Sorted module lists, one per shard.

    Raises
    ------
    ValueError
        If the count does not fit the unique module list.
    """
    if not 1 <= count <= min(len(modules), MAXIMUM_SHARDS) or len(set(modules)) != len(modules):
        raise ValueError("shard count must fit the unique discovered module list")
    if not timings:
        return [modules[index::count] for index in range(count)]
    default = statistics.median(timings.values())
    shards: list[list[str]] = [[] for _ in range(count)]
    loads = [(0.0, index) for index in range(count)]
    for name in sorted(modules, key=lambda item: (-timings.get(item, default), item)):
        load, index = heapq.heappop(loads)
        shards[index].append(name)
        heapq.heappush(loads, (load + timings.get(name, default), index))
    return [sorted(shard) for shard in shards]


def summarise(
    shards: list[list[str]], timings: dict[str, float], target_seconds: float
) -> dict[str, Any]:
    """Return projected shard loads and the growth findings of a plan.

    Parameters
    ----------
    shards : list[list[str]]
        Planned module lists.
    timings : dict[str, float]
        Snapshot the plan used; unknown modules weigh its median.
    target_seconds : float
        Projected shard test time the suite should stay under.

    Returns
    -------
    dict[str, Any]
        ``projected_seconds`` per shard (None for a cold plan), ``recommended_shards``
        when the target is exceeded, and ``dominant_modules`` whose own duration
        exceeds the target.
    """
    if not timings:
        return {"projected_seconds": None, "recommended_shards": None, "dominant_modules": []}
    default = statistics.median(timings.values())
    loads = [round(sum(timings.get(name, default) for name in shard), 1) for shard in shards]
    recommended = None
    if max(loads) > target_seconds:
        needed = math.ceil(sum(loads) / target_seconds)
        recommended = min(MAXIMUM_SHARDS, max(len(shards) + 1, needed))
    dominant = sorted(
        name for shard in shards for name in shard if timings.get(name, default) > target_seconds
    )
    return {
        "projected_seconds": loads,
        "recommended_shards": recommended,
        "dominant_modules": dominant,
    }


def _write_lines(path: Path, names: Sequence[str]) -> None:
    """Write one module path per line.

    Parameters
    ----------
    path : Path
        Destination file.
    names : Sequence[str]
        Module paths in order.
    """
    path.write_text("".join(f"{name}\n" for name in names), encoding="utf-8")


def _lines(path: Path) -> list[str]:
    """Read one module path per line.

    Parameters
    ----------
    path : Path
        Source file.

    Returns
    -------
    list[str]
        Module paths in file order.
    """
    return path.read_text(encoding="utf-8").splitlines()


def plan(
    root: Path,
    count: int,
    timings: Path | None,
    output: Path,
    target_seconds: float = DEFAULT_TARGET_SECONDS,
) -> dict[str, Any]:
    """Write the inventory, shard lists, the snapshot used and the plan summary.

    Parameters
    ----------
    root : Path
        Repository root.
    count : int
        Number of shards.
    timings : Path | None
        Timing snapshot, or None for a cold plan.
    output : Path
        New or empty directory that receives the plan.
    target_seconds : float
        Projected shard test time above which the summary recommends more shards.

    Returns
    -------
    dict[str, Any]
        The plan summary that was written to ``summary.json``.

    Raises
    ------
    ValueError
        If the target is not positive finite, the output is not empty, or the plan
        does not verify.
    """
    if not math.isfinite(target_seconds) or target_seconds <= 0:
        raise ValueError("target seconds must be positive finite")
    if output.exists() and any(output.iterdir()):
        raise ValueError("plan output directory must be new or empty")
    snapshot = read_timings(timings)
    modules = discover(root)
    shards = partition(modules, count, snapshot)
    output.mkdir(parents=True, exist_ok=True)
    _write_lines(output / "inventory.txt", modules)
    for index, shard in enumerate(shards):
        _write_lines(output / f"shard-{index}.txt", shard)
    (output / "timings-used.json").write_text(
        json.dumps({"schema": SCHEMA, "durations": snapshot}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = {"count": count, "modules": len(modules), "cold": not snapshot}
    summary.update(summarise(shards, snapshot, target_seconds))
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    verify(root, output, count)
    return summary


def verify(root: Path, directory: Path, count: int) -> None:
    """Require exactly the planned shards, nonempty, disjoint and complete.

    Parameters
    ----------
    root : Path
        Repository root whose current test modules the plan must cover.
    directory : Path
        Plan directory.
    count : int
        Expected number of shards.

    Raises
    ------
    ValueError
        If a shard is missing, extra, empty or overlapping, or the shards do not
        cover exactly the current inventory.
    """
    inventory = _lines(directory / "inventory.txt")
    if inventory != discover(root):
        raise ValueError("plan inventory differs from the current test modules")
    planned = sorted(path.name for path in directory.glob("shard-*.txt"))
    if planned != sorted(f"shard-{index}.txt" for index in range(count)):
        raise ValueError(f"plan must hold exactly shards 0 .. {count - 1}")
    seen: list[str] = []
    for index in range(count):
        names = _lines(directory / f"shard-{index}.txt")
        if not names:
            raise ValueError(f"shard {index} is empty")
        seen.extend(names)
    if len(seen) != len(set(seen)) or sorted(seen) != inventory:
        raise ValueError("shards must cover every module exactly once")


def verify_matrix(workflow: Path, job: str, count: int) -> None:
    """Require the job's ``shard`` matrix to be exactly ``0 .. count - 1``.

    Parameters
    ----------
    workflow : Path
        Workflow file.
    job : str
        Job identifier inside the workflow.
    count : int
        Planned shard count.

    Raises
    ------
    ValueError
        If the job or its matrix is missing, or the matrix differs from the count.
    """
    document = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    try:
        matrix = document["jobs"][job]["strategy"]["matrix"]["shard"]
    except (KeyError, TypeError) as error:
        raise ValueError(f"job {job!r} has no shard matrix") from error
    if matrix != list(range(count)):
        raise ValueError(f"job {job!r} shard matrix must be 0 .. {count - 1}")


def _shard_report(path: Path) -> dict[str, float]:
    """Read one shard's executed modules and their measured seconds.

    Parameters
    ----------
    path : Path
        Report written by the shard timing plugin.

    Returns
    -------
    dict[str, float]
        Measured seconds per executed module (zero allowed, never negative).

    Raises
    ------
    ValueError
        If the report is malformed.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != REPORT_SCHEMA:
        raise ValueError(f"unsupported shard report {path.name}")
    durations = data.get("durations")
    if not isinstance(durations, dict):
        raise ValueError(f"shard report {path.name} durations must be an object")
    result: dict[str, float] = {}
    for name, value in durations.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"shard report {path.name} holds an invalid duration")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"shard report {path.name} holds an invalid duration")
        result[str(name)] = float(value)
    return result


def record(
    directory: Path,
    reports: Path,
    count: int,
    previous: Path | None,
    output: Path,
    smoothing: float = DEFAULT_SMOOTHING,
) -> dict[str, float]:
    """Require every shard to have run its plan, then write the next snapshot.

    Parameters
    ----------
    directory : Path
        Plan directory of this run.
    reports : Path
        Directory holding ``shard-<k>.json`` from every shard.
    count : int
        Planned shard count.
    previous : Path | None
        Snapshot the plan used, or None.
    output : Path
        Destination of the next snapshot.
    smoothing : float
        Weight of the new measurement against the previous value, in (0, 1].

    Returns
    -------
    dict[str, float]
        The durations written, one per inventory module.

    Raises
    ------
    ValueError
        If the smoothing is out of range, a report is missing or malformed, or a
        shard did not run exactly its planned modules.
    """
    if not 0 < smoothing <= 1:
        raise ValueError("smoothing must be in (0, 1]")
    inventory = _lines(directory / "inventory.txt")
    measured: dict[str, float] = {}
    for index in range(count):
        executed = _shard_report(reports / f"shard-{index}.json")
        if sorted(executed) != _lines(directory / f"shard-{index}.txt"):
            raise ValueError(f"shard {index} did not run exactly its planned modules")
        measured.update(executed)
    old = read_timings(previous)
    durations: dict[str, float] = {}
    for name in inventory:
        seconds = max(measured[name], 0.001)
        if name in old:
            seconds = smoothing * seconds + (1 - smoothing) * old[name]
        durations[name] = round(seconds, 3)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({"schema": SCHEMA, "durations": durations}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return durations


def _warn(summary: dict[str, Any]) -> None:
    """Print GitHub warning annotations for a plan that outgrew its shards.

    Parameters
    ----------
    summary : dict[str, Any]
        Plan summary.
    """
    if summary["cold"]:
        print("::warning::cold shard plan: no timing snapshot, deterministic round robin")
    if summary["recommended_shards"] is not None:
        longest = max(summary["projected_seconds"])
        print(
            f"::warning::longest projected shard {longest:.0f} s exceeds the target; "
            f"{summary['recommended_shards']} shards would meet it"
        )
    for name in summary["dominant_modules"]:
        print(f"::warning::{name} alone exceeds the shard target; split the module")


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command.

    Parameters
    ----------
    argv : Sequence[str] | None
        Command-line arguments, or the process arguments when None.

    Returns
    -------
    int
        0 on success, 2 when an input is refused.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path())
    commands = parser.add_subparsers(dest="command", required=True)
    planning = commands.add_parser("plan")
    planning.add_argument("--count", type=int, required=True)
    planning.add_argument("--timings", type=Path)
    planning.add_argument("--output", type=Path, required=True)
    planning.add_argument("--target-seconds", type=float, default=DEFAULT_TARGET_SECONDS)
    checking = commands.add_parser("verify")
    checking.add_argument("--plan", type=Path, required=True)
    checking.add_argument("--count", type=int, required=True)
    matrix = commands.add_parser("verify-matrix")
    matrix.add_argument("--workflow", type=Path, required=True)
    matrix.add_argument("--job", required=True)
    matrix.add_argument("--count", type=int, required=True)
    recording = commands.add_parser("record")
    recording.add_argument("--plan", type=Path, required=True)
    recording.add_argument("--reports", type=Path, required=True)
    recording.add_argument("--count", type=int, required=True)
    recording.add_argument("--previous", type=Path)
    recording.add_argument("--output", type=Path, required=True)
    recording.add_argument("--smoothing", type=float, default=DEFAULT_SMOOTHING)
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "plan":
            summary = plan(
                arguments.root,
                arguments.count,
                arguments.timings,
                arguments.output,
                arguments.target_seconds,
            )
            print(json.dumps(summary, sort_keys=True))
            _warn(summary)
        elif arguments.command == "verify":
            verify(arguments.root, arguments.plan, arguments.count)
        elif arguments.command == "verify-matrix":
            verify_matrix(arguments.workflow, arguments.job, arguments.count)
        else:
            durations = record(
                arguments.plan,
                arguments.reports,
                arguments.count,
                arguments.previous,
                arguments.output,
                arguments.smoothing,
            )
            print(json.dumps({"modules": len(durations)}, sort_keys=True))
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"ci_test_shards: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
