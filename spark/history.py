"""Write the full load history as Parquet, one folder per region and year.

    python spark/history.py duckdb data/staged/load.parquet out/
    python spark/history.py spark  data/staged/load.parquet out/

Both engines do the same job: keep the newest fetched copy of each source, region and hour,
then replace out/ completely. Choosing between sources is left to dbt.
Install spark/requirements.txt first; Spark also needs Java 17 or 21. On Windows, run it in WSL.
"""
import sys
import time

KEY = ["source", "region", "hour_start_utc"]
# Files fetched in one run share fetched_at_utc, so ties are broken on the rest of the row.
# Without this the two engines could each keep a different copy.
NEWEST = ["fetched_at_utc", "raw_path", "local_label", "load_mw"]


def with_duckdb(src, out):
    import duckdb

    order = ", ".join(f"{c} DESC NULLS LAST" for c in NEWEST)
    with duckdb.connect() as con:
        con.execute(f"""
            COPY (
                SELECT *, year(hour_start_utc) AS year
                FROM read_parquet(?)
                QUALIFY row_number() OVER (PARTITION BY {", ".join(KEY)} ORDER BY {order}) = 1
            ) TO '{str(out).replace("'", "''")}' (FORMAT parquet, PARTITION_BY (region, year), OVERWRITE true)
        """, [str(src)])


def spark_session():
    from pyspark.sql import SparkSession

    return (SparkSession.builder.master("local[*]").appName("load-history")
            .config("spark.driver.memory", "2g")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "16")  # the default 200 is for clusters
            .config("spark.ui.enabled", "false")
            .getOrCreate())


def with_spark(src, out, spark=None):
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    spark = spark or spark_session()
    newest = Window.partitionBy(*KEY).orderBy(*[F.col(c).desc_nulls_last() for c in NEWEST])
    (spark.read.parquet(str(src))
        .withColumn("n", F.row_number().over(newest)).filter("n = 1").drop("n")
        .withColumn("year", F.year("hour_start_utc"))
        .repartition("region", "year")  # one file per folder instead of up to 16
        .write.mode("overwrite").partitionBy("region", "year").parquet(str(out)))


if __name__ == "__main__":
    engine, src, out = sys.argv[1:]
    start = time.perf_counter()
    {"duckdb": with_duckdb, "spark": with_spark}[engine](src, out)
    print(f"{engine}: {time.perf_counter() - start:.3f} s")
