# Daily refresh in Airflow

One container runs one DAG: `download`, `parse`, `check_fresh`, `dbt_build_and_export`. The tasks
only call the repo's scripts. From the repo root, in WSL on Windows:

    docker compose -f airflow/docker-compose.yml up -d    # UI at http://localhost:8080, no login
    docker compose -f airflow/docker-compose.yml down     # add -v to forget past runs

- **Starting it runs the DAG at once**, for the last scheduled time. After that it runs daily at
  15:00 UTC, but only while the container is up. Nothing starts it for you, even after a reboot.
- To run it again: `docker compose -f airflow/docker-compose.yml exec airflow airflow dags trigger last_clock_change`
- A task that still fails after its retries adds a line to `data/alerts.log`. No message is sent.
- If one site is down, the other sources are still processed. `check_fresh.py` stops the run before
  the build once any source is older than its limit.
- It is Airflow's all-in-one mode with SQLite: fine for one person's machine, not for a shared server.

Tests: see the "DAG tests" step in `.github/workflows/ci.yml`.
