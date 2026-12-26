"""Refresh the data once a day. Each task only calls a script; the logic lives in the scripts.

Every script can be run again at any time: the download skips what isn't due and never
overwrites, and the later steps rebuild their output and swap it in when complete.
"""
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

REPO = Path(os.environ.get("REPO_DIR") or Path(__file__).resolve().parents[2])


def log_failure(context):
    """Runs once a task is out of retries. One JSON line; nothing leaves this machine."""
    ti = context["ti"]
    line = {"at_utc": datetime.now(UTC).isoformat(timespec="seconds"), "dag": ti.dag_id, "task": ti.task_id,
            "run": ti.run_id, "tries": ti.try_number, "error": str(context.get("exception"))[:500]}
    log = REPO / "data" / "alerts.log"
    log.parent.mkdir(exist_ok=True)
    with log.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(line) + "\n")


def script(task_id, command, env="root", **kwargs):
    # The repo's own .venv may belong to Windows, so uv keeps separate ones here.
    return BashOperator(task_id=task_id, bash_command=f"uv run --frozen {command}", cwd=str(REPO), append_env=True,
                        env={"UV_PROJECT_ENVIRONMENT": f"/opt/airflow/envs/{env}"}, **kwargs)


with DAG(
    "last_clock_change",
    schedule="0 15 * * *",  # UTC; by then Ontario's file for the day before is out
    start_date=datetime(2026, 12, 1, tzinfo=UTC),
    catchup=False,  # the sources only serve "now", so a missed day can't be replayed
    max_active_runs=1,  # two runs would write the same files
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5), "execution_timeout": timedelta(minutes=30),
                  "on_failure_callback": log_failure},
) as dag:
    download = script("download", "python ingest/download.py")
    # One site being down mustn't hold up the others. The failure is still logged, and
    # check_fresh stops the run if the missing data starts to matter.
    parse = script("parse", "python ingest/parse.py", trigger_rule="all_done")
    # Before the build, because dbt/run.py builds, tests and exports in one step.
    fresh = script("check_fresh", "python airflow/check_fresh.py", retries=0)  # a retry can't make data newer
    build = script("dbt_build_and_export", "--project dbt python dbt/run.py --only staged", env="dbt")

    download >> parse >> fresh >> build
