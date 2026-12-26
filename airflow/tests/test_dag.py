"""Needs Airflow (airflow/requirements-test.txt), so it runs apart from tests/."""
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from airflow.dag_processing.dagbag import DagBag

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "airflow"))
sys.path.insert(0, str(REPO / "airflow" / "dags"))
import check_fresh  # noqa: E402
import last_clock_change  # noqa: E402


@pytest.fixture(scope="module")
def dag():
    bag = DagBag(REPO / "airflow" / "dags")
    assert bag.import_errors == {}
    assert list(bag.dags) == ["last_clock_change"]
    return bag.dags["last_clock_change"]


def test_order(dag):
    after = {t.task_id: t.downstream_task_ids for t in dag.tasks}
    assert after == {"download": {"parse"}, "parse": {"check_fresh"}, "check_fresh": {"dbt_build_and_export"},
                     "dbt_build_and_export": set()}


def test_failures_are_retried_then_logged(dag):
    assert {t.task_id: t.retries for t in dag.tasks} == {"download": 2, "parse": 2, "check_fresh": 0,
                                                         "dbt_build_and_export": 2}
    assert all(t.on_failure_callback for t in dag.tasks)


def test_runs_never_overlap_or_pile_up(dag):
    assert (dag.max_active_runs, dag.catchup) == (1, False)


def test_every_command_calls_a_script_that_exists(dag):
    for task in dag.tasks:
        path = re.search(r"python (\S+\.py)", task.bash_command)[1]
        assert (REPO / path).is_file(), path


def test_only_a_failed_download_is_let_through(dag):
    assert {t.task_id for t in dag.tasks if t.trigger_rule != "all_success"} == {"parse"}


def test_failure_becomes_one_line_in_the_alert_log(tmp_path, monkeypatch):
    monkeypatch.setattr(last_clock_change, "REPO", tmp_path)
    ti = SimpleNamespace(dag_id="d", task_id="parse", run_id="r", try_number=3)
    for _ in range(2):
        last_clock_change.log_failure({"ti": ti, "exception": ValueError("two\nlines")})
    lines = (tmp_path / "data" / "alerts.log").read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["task"] == "parse" and json.loads(lines[0])["error"] == "two\nlines"


NOW = datetime(2026, 12, 26, 12)


def staged(folder, **hours_old):
    """Every series one hour old unless told otherwise; None leaves it out."""
    for table, (key, hour, limits) in check_fresh.LIMITS.items():
        ages = {n: hours_old.get(f"{table}_{n}", 1) for n in limits}
        pd.DataFrame([{key: n, hour: NOW - timedelta(hours=a)} for n, a in ages.items() if a is not None]
                     ).to_parquet(folder / f"{table}.parquet")
    return list(check_fresh.stale(folder, NOW))


def test_fresh_data_passes(tmp_path):
    assert staged(tmp_path) == []


def test_old_or_missing_series_are_named(tmp_path):
    problems = staged(tmp_path, load_AB=49, load_BC=100, weather_QC=None)
    assert [p.split(":")[0] for p in problems] == ["load AB", "weather QC"]
