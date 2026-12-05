# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

"""Plan, verify and record the duration-balanced CI test shards on real files."""

import json
import os
import re
import runpy
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest
import yaml

import ci_test_shards as shards
from tests.conftest import SOURCE, source_python


def _repository(root: Path, names: list[str]) -> Path:
    """Create a repository with the given test modules and one helper module.

    Parameters
    ----------
    root : Path
        Directory that becomes the repository.
    names : list[str]
        Repository-relative test module paths to create.

    Returns
    -------
    Path
        The repository root.
    """
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("def test_ok() -> None:\n    assert True\n", encoding="utf-8")
    (root / "tests/helper.py").write_text("VALUE = 1\n", encoding="utf-8")
    return root


def _snapshot(path: Path, durations: dict[str, object], schema: str = shards.SCHEMA) -> Path:
    """Write one timing snapshot.

    Parameters
    ----------
    path : Path
        Destination.
    durations : dict[str, object]
        Durations to record, valid or not.
    schema : str
        Schema identifier to write.

    Returns
    -------
    Path
        The written path.
    """
    path.write_text(json.dumps({"schema": schema, "durations": durations}), encoding="utf-8")
    return path


MODULES = [f"tests/test_m{index}.py" for index in range(6)] + ["tests/domain/test_d.py"]


def test_discovery_lists_test_modules_only_and_sorted(tmp_path: Path) -> None:
    """Discover nested test modules and ignore helpers."""
    root = _repository(tmp_path, MODULES)
    assert shards.discover(root) == sorted(MODULES)


@pytest.mark.parametrize("value", [True, "1", None, float("nan"), float("inf"), 0, -1.5])
def test_snapshot_refuses_values_that_are_not_positive_finite_seconds(
    tmp_path: Path, value: object
) -> None:
    """Refuse booleans, strings, null, non-finite, zero and negative durations."""
    path = _snapshot(tmp_path / "t.json", {"tests/test_a.py": value})
    with pytest.raises(ValueError, match="positive finite seconds"):
        shards.read_timings(path)


def test_snapshot_reading(tmp_path: Path) -> None:
    """Read a valid snapshot; a missing or absent snapshot is a cold run."""
    assert shards.read_timings(None) == {}
    assert shards.read_timings(tmp_path / "missing.json") == {}
    path = _snapshot(tmp_path / "t.json", {"tests/test_a.py": 2, "tests/test_b.py": 0.5})
    assert shards.read_timings(path) == {"tests/test_a.py": 2.0, "tests/test_b.py": 0.5}
    with pytest.raises(ValueError, match="unsupported"):
        shards.read_timings(_snapshot(tmp_path / "s.json", {}, schema="other"))
    (tmp_path / "l.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported"):
        shards.read_timings(tmp_path / "l.json")
    (tmp_path / "d.json").write_text(
        json.dumps({"schema": shards.SCHEMA, "durations": []}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="must be an object"):
        shards.read_timings(tmp_path / "d.json")


@pytest.mark.parametrize("count", [0, 8, shards.MAXIMUM_SHARDS + 1])
def test_partition_refuses_a_count_that_does_not_fit(count: int) -> None:
    """Refuse zero shards, more shards than modules and more than the maximum."""
    with pytest.raises(ValueError, match="shard count"):
        shards.partition(MODULES, count, {})


def test_partition_refuses_duplicate_modules() -> None:
    """Refuse a module list that names one module twice."""
    with pytest.raises(ValueError, match="shard count"):
        shards.partition(["tests/test_a.py", "tests/test_a.py"], 1, {})


def test_cold_partition_is_a_deterministic_round_robin() -> None:
    """Split a cold plan by position over the sorted list."""
    modules = sorted(MODULES)
    assert shards.partition(modules, 3, {}) == [modules[0::3], modules[1::3], modules[2::3]]


def test_warm_partition_places_the_longest_first_and_unknown_at_the_median() -> None:
    """Balance by duration; a module without a record weighs the median."""
    modules = ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py", "tests/test_new.py"]
    timings = {"tests/test_a.py": 10.0, "tests/test_b.py": 4.0, "tests/test_c.py": 3.0}
    assert shards.partition(modules, 2, timings) == [
        ["tests/test_a.py"],
        ["tests/test_b.py", "tests/test_c.py", "tests/test_new.py"],
    ]


def test_summary_of_cold_warm_and_outgrown_plans() -> None:
    """Report nothing for a cold plan, loads for a warm one and growth when outgrown."""
    plan = [["tests/test_a.py"], ["tests/test_b.py", "tests/test_c.py"]]
    cold = shards.summarise(plan, {}, 10.0)
    assert cold == {"projected_seconds": None, "recommended_shards": None, "dominant_modules": []}
    timings = {"tests/test_a.py": 4.0, "tests/test_b.py": 3.0, "tests/test_c.py": 2.0}
    warm = shards.summarise(plan, timings, 10.0)
    assert warm == {
        "projected_seconds": [4.0, 5.0],
        "recommended_shards": None,
        "dominant_modules": [],
    }
    grown = shards.summarise(plan, timings, 3.5)
    assert grown["recommended_shards"] == 3
    assert grown["dominant_modules"] == ["tests/test_a.py"]


def test_cold_plan_writes_and_verifies_every_shard(tmp_path: Path) -> None:
    """Write the inventory, every shard, the empty snapshot used and the cold summary."""
    root = _repository(tmp_path / "repo", MODULES)
    output = tmp_path / "plan"
    summary = shards.plan(root, 3, tmp_path / "absent.json", output)
    assert summary == {
        "count": 3,
        "modules": 7,
        "cold": True,
        "projected_seconds": None,
        "recommended_shards": None,
        "dominant_modules": [],
    }
    assert (output / "inventory.txt").read_text(encoding="utf-8").split() == sorted(MODULES)
    used = json.loads((output / "timings-used.json").read_text(encoding="utf-8"))
    assert used == {"schema": shards.SCHEMA, "durations": {}}
    assert json.loads((output / "summary.json").read_text(encoding="utf-8")) == summary


def test_warm_plan_uses_the_snapshot(tmp_path: Path) -> None:
    """Record the snapshot the plan used and its projected loads."""
    root = _repository(tmp_path / "repo", MODULES)
    timings = _snapshot(tmp_path / "t.json", {name: 1.0 for name in MODULES})
    summary = shards.plan(root, 7, timings, tmp_path / "plan", target_seconds=5.0)
    assert summary["cold"] is False
    assert summary["projected_seconds"] == [1.0] * 7


@pytest.mark.parametrize("target", [0.0, -1.0, float("nan"), float("inf")])
def test_plan_refuses_a_target_that_is_not_positive_finite(tmp_path: Path, target: float) -> None:
    """Refuse a target that cannot bound a shard."""
    root = _repository(tmp_path / "repo", MODULES)
    with pytest.raises(ValueError, match="target"):
        shards.plan(root, 2, None, tmp_path / "plan", target_seconds=target)


def test_plan_refuses_a_used_output_directory(tmp_path: Path) -> None:
    """Never mix a new plan into an existing one."""
    root = _repository(tmp_path / "repo", MODULES)
    output = tmp_path / "plan"
    output.mkdir()
    (output / "stale.txt").write_text("x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="new or empty"):
        shards.plan(root, 2, None, output)


def _planned(tmp_path: Path, count: int = 3) -> tuple[Path, Path]:
    """Return a repository and its verified cold plan.

    Parameters
    ----------
    tmp_path : Path
        Test directory.
    count : int
        Number of shards.

    Returns
    -------
    tuple[Path, Path]
        Repository root and plan directory.
    """
    root = _repository(tmp_path / "repo", MODULES)
    output = tmp_path / "plan"
    shards.plan(root, count, None, output)
    return root, output


def test_verify_refuses_a_plan_that_no_longer_matches_the_modules(tmp_path: Path) -> None:
    """Refuse a plan after a test module was added."""
    root, output = _planned(tmp_path)
    (root / "tests/test_added.py").write_text("def test_x() -> None:\n    pass\n", encoding="utf-8")
    with pytest.raises(ValueError, match="inventory differs"):
        shards.verify(root, output, 3)


def test_verify_refuses_missing_and_extra_shards(tmp_path: Path) -> None:
    """Require exactly the planned shard files."""
    root, output = _planned(tmp_path)
    with pytest.raises(ValueError, match="exactly shards"):
        shards.verify(root, output, 4)
    (output / "shard-2.txt").unlink()
    with pytest.raises(ValueError, match="exactly shards"):
        shards.verify(root, output, 3)


def test_verify_refuses_an_empty_shard(tmp_path: Path) -> None:
    """Refuse a shard without modules."""
    root, output = _planned(tmp_path)
    (output / "shard-1.txt").write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="shard 1 is empty"):
        shards.verify(root, output, 3)


def test_verify_refuses_a_module_planned_twice(tmp_path: Path) -> None:
    """Refuse overlapping shards even when every module is present."""
    root, output = _planned(tmp_path)
    first = (output / "shard-0.txt").read_text(encoding="utf-8")
    (output / "shard-1.txt").write_text(
        (output / "shard-1.txt").read_text(encoding="utf-8") + first, encoding="utf-8"
    )
    with pytest.raises(ValueError, match="exactly once"):
        shards.verify(root, output, 3)


def _workflow(path: Path, document: object) -> Path:
    """Write one workflow document.

    Parameters
    ----------
    path : Path
        Destination.
    document : object
        Parsed workflow to serialise.

    Returns
    -------
    Path
        The written path.
    """
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    return path


def test_matrix_must_equal_the_planned_count(tmp_path: Path) -> None:
    """Accept exactly 0 .. count - 1 and refuse any other matrix or shape."""
    good = {"jobs": {"test-shard": {"strategy": {"matrix": {"shard": [0, 1, 2]}}}}}
    shards.verify_matrix(_workflow(tmp_path / "a.yml", good), "test-shard", 3)
    with pytest.raises(ValueError, match="must be 0 .. 3"):
        shards.verify_matrix(_workflow(tmp_path / "b.yml", good), "test-shard", 4)
    with pytest.raises(ValueError, match="no shard matrix"):
        shards.verify_matrix(_workflow(tmp_path / "c.yml", good), "other", 3)
    with pytest.raises(ValueError, match="no shard matrix"):
        shards.verify_matrix(_workflow(tmp_path / "d.yml", ["not", "a", "mapping"]), "x", 3)


def _reports(output: Path, reports: Path, count: int, seconds: float = 1.0) -> None:
    """Write one report per shard that ran exactly its plan.

    Parameters
    ----------
    output : Path
        Plan directory.
    reports : Path
        Destination directory of the reports.
    count : int
        Number of shards.
    seconds : float
        Duration given to every module.
    """
    reports.mkdir(parents=True, exist_ok=True)
    for index in range(count):
        names = (output / f"shard-{index}.txt").read_text(encoding="utf-8").split()
        (reports / f"shard-{index}.json").write_text(
            json.dumps(
                {"schema": shards.REPORT_SCHEMA, "durations": dict.fromkeys(names, seconds)}
            ),
            encoding="utf-8",
        )


def test_record_folds_measurements_into_the_previous_snapshot(tmp_path: Path) -> None:
    """Smooth known modules, take new ones as measured and floor a zero at one millisecond."""
    root, output = _planned(tmp_path)
    reports = tmp_path / "reports"
    _reports(output, reports, 3, seconds=4.0)
    zero = json.loads((reports / "shard-0.json").read_text(encoding="utf-8"))
    first = sorted(zero["durations"])[0]
    zero["durations"][first] = 0
    (reports / "shard-0.json").write_text(json.dumps(zero), encoding="utf-8")
    known = sorted(MODULES)[-1]
    previous = _snapshot(tmp_path / "previous.json", {known: 2.0, "tests/test_gone.py": 9.0})
    target = tmp_path / "out/timings.json"
    durations = shards.record(output, reports, 3, previous, target, smoothing=0.5)
    assert set(durations) == set(MODULES)
    assert durations[known] == 3.0
    assert durations[first] == 0.001
    written = json.loads(target.read_text(encoding="utf-8"))
    assert written == {"schema": shards.SCHEMA, "durations": durations}


@pytest.mark.parametrize("smoothing", [0.0, 1.5, -0.1])
def test_record_refuses_smoothing_out_of_range(tmp_path: Path, smoothing: float) -> None:
    """Accept only a smoothing weight in (0, 1]."""
    _, output = _planned(tmp_path)
    with pytest.raises(ValueError, match="smoothing"):
        shards.record(output, tmp_path, 3, None, tmp_path / "t.json", smoothing=smoothing)


def test_record_refuses_a_shard_that_ran_another_list(tmp_path: Path) -> None:
    """Require each shard to have run exactly its planned modules."""
    _, output = _planned(tmp_path)
    reports = tmp_path / "reports"
    _reports(output, reports, 3)
    report = json.loads((reports / "shard-2.json").read_text(encoding="utf-8"))
    report["durations"]["tests/test_extra.py"] = 1.0
    (reports / "shard-2.json").write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(ValueError, match="shard 2 did not run exactly"):
        shards.record(output, reports, 3, None, tmp_path / "t.json")


@pytest.mark.parametrize(
    ("document", "message"),
    [
        ([], "unsupported shard report"),
        ({"schema": "other", "durations": {}}, "unsupported shard report"),
        ({"schema": shards.REPORT_SCHEMA, "durations": []}, "must be an object"),
        ({"schema": shards.REPORT_SCHEMA, "durations": {"tests/a.py": True}}, "invalid duration"),
        ({"schema": shards.REPORT_SCHEMA, "durations": {"tests/a.py": "1"}}, "invalid duration"),
        ({"schema": shards.REPORT_SCHEMA, "durations": {"tests/a.py": -1}}, "invalid duration"),
    ],
)
def test_record_refuses_a_malformed_shard_report(
    tmp_path: Path, document: object, message: str
) -> None:
    """Refuse a report that is not a mapping of non-negative finite seconds."""
    _, output = _planned(tmp_path)
    reports = tmp_path / "reports"
    _reports(output, reports, 3)
    (reports / "shard-0.json").write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        shards.record(output, reports, 3, None, tmp_path / "t.json")


def test_record_refuses_a_non_finite_duration(tmp_path: Path) -> None:
    """Refuse NaN, which JSON can carry as an extension."""
    _, output = _planned(tmp_path)
    reports = tmp_path / "reports"
    _reports(output, reports, 3)
    (reports / "shard-0.json").write_text(
        '{"schema": "' + shards.REPORT_SCHEMA + '", "durations": {"tests/a.py": NaN}}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="invalid duration"):
        shards.record(output, reports, 3, None, tmp_path / "t.json")


def test_warnings_name_a_cold_plan_growth_and_dominant_modules(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Annotate a cold plan, an outgrown plan and a module longer than the target."""
    shards._warn(
        {
            "cold": True,
            "projected_seconds": None,
            "recommended_shards": None,
            "dominant_modules": [],
        }
    )
    shards._warn(
        {
            "cold": False,
            "projected_seconds": [700.0, 100.0],
            "recommended_shards": 3,
            "dominant_modules": ["tests/test_big.py"],
        }
    )
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "::warning::cold shard plan: no timing snapshot, deterministic round robin",
        "::warning::longest projected shard 700 s exceeds the target; 3 shards would meet it",
        "::warning::tests/test_big.py alone exceeds the shard target; split the module",
    ]


def test_command_line_runs_every_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Plan, verify, check the matrix and record through the command line."""
    root = _repository(tmp_path / "repo", MODULES)
    plan = tmp_path / "plan"
    base = ["--root", str(root)]
    assert shards.main([*base, "plan", "--count", "2", "--output", str(plan)]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[0])["cold"] is True
    assert shards.main([*base, "verify", "--plan", str(plan), "--count", "2"]) == 0
    workflow = _workflow(
        tmp_path / "w.yml", {"jobs": {"s": {"strategy": {"matrix": {"shard": [0, 1]}}}}}
    )
    matrix = ["verify-matrix", "--workflow", str(workflow), "--job", "s", "--count", "2"]
    assert shards.main([*base, *matrix]) == 0
    reports = tmp_path / "reports"
    _reports(plan, reports, 2)
    record = [
        "record",
        "--plan",
        str(plan),
        "--reports",
        str(reports),
        "--count",
        "2",
        "--previous",
        str(plan / "timings-used.json"),
        "--output",
        str(tmp_path / "timings.json"),
    ]
    capsys.readouterr()
    assert shards.main([*base, *record]) == 0
    assert json.loads(capsys.readouterr().out) == {"modules": 7}


def test_command_line_refuses_without_a_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report a refused input on stderr with exit 2."""
    root = _repository(tmp_path / "repo", MODULES)
    arguments = ["--root", str(root), "verify", "--plan", str(tmp_path / "none"), "--count", "2"]
    assert shards.main(arguments) == 2
    assert capsys.readouterr().err.startswith("ci_test_shards: ")


def test_script_entry_point_runs_main(tmp_path: Path) -> None:
    """Run the module as a script and exit with the command's status."""
    root = _repository(tmp_path / "repo", MODULES)
    arguments = ["--root", str(root), "verify", "--plan", str(tmp_path / "none"), "--count", "1"]
    saved = sys.argv
    sys.argv = [str(SOURCE / "tools/ci_test_shards.py"), *arguments]
    try:
        with pytest.raises(SystemExit) as stopped:
            runpy.run_path(str(SOURCE / "tools/ci_test_shards.py"), run_name="__main__")
    finally:
        sys.argv = saved
    assert stopped.value.code == 2


def test_shard_plugin_records_every_executed_module(tmp_path: Path) -> None:
    """Record each executed module and its summed seconds from a real pytest session."""
    suite = tmp_path / "suite"
    for name in ("test_one.py", "test_two.py"):
        (suite / "tests").mkdir(parents=True, exist_ok=True)
        (suite / "tests" / name).write_text(
            "def test_a() -> None:\n    assert True\n\n\ndef test_b() -> None:\n    assert True\n",
            encoding="utf-8",
        )
    report = tmp_path / "reports/shard-0.json"
    environment = {
        **os.environ,
        "SPIKE_LOG_SHARD_REPORT": str(report),
        "PYTHONPATH": str(SOURCE / "tools"),
    }
    command = source_python(
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "ci_shard_timings",
        "--rootdir",
        str(suite),
        "-c",
        os.devnull,
        "tests",
    )
    result = subprocess.run(
        command, cwd=suite, env=environment, capture_output=True, check=False, timeout=300
    )
    assert result.returncode == 0, result.stdout.decode() + result.stderr.decode()
    written = json.loads(report.read_text(encoding="utf-8"))
    assert written["schema"] == shards.REPORT_SCHEMA
    durations = cast(dict[str, float], written["durations"])
    assert sorted(durations) == ["tests/test_one.py", "tests/test_two.py"]
    assert all(value >= 0 for value in durations.values())


def test_shard_plugin_stays_silent_without_a_destination(tmp_path: Path) -> None:
    """Write nothing when no report destination is configured."""
    suite = tmp_path / "suite"
    (suite / "tests").mkdir(parents=True)
    (suite / "tests/test_one.py").write_text(
        "def test_a() -> None:\n    assert True\n", encoding="utf-8"
    )
    environment = {
        key: value for key, value in os.environ.items() if key != "SPIKE_LOG_SHARD_REPORT"
    }
    environment["PYTHONPATH"] = str(SOURCE / "tools")
    command = source_python(
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "ci_shard_timings",
        "--rootdir",
        str(suite),
        "-c",
        os.devnull,
        "tests",
    )
    result = subprocess.run(
        command, cwd=suite, env=environment, capture_output=True, check=False, timeout=300
    )
    assert result.returncode == 0, result.stdout.decode() + result.stderr.decode()
    assert not any(suite.rglob("*.json"))


def test_hosted_matrix_and_make_targets_agree_on_the_shard_count() -> None:
    """Keep the workflow matrix, the Makefile count and the coverage job's dependency aligned."""
    workflow = yaml.safe_load((SOURCE / ".github/workflows/pre-commit.yml").read_bytes())
    found = re.search(r"^TEST_SHARDS := (\d+)$", (SOURCE / "Makefile").read_text(), re.M)
    assert found is not None
    count = int(found.group(1))
    jobs = workflow["jobs"]
    assert jobs["test-shard"]["strategy"]["matrix"]["shard"] == list(range(count))
    assert jobs["test-shard"]["strategy"]["fail-fast"] is False
    assert jobs["tests"]["needs"] == ["test-shard"]
    assert jobs["tests"]["name"] == "Infrastructure tests"
    runs = [step.get("run") for step in jobs["tests"]["steps"]]
    assert "make test-coverage" in runs
