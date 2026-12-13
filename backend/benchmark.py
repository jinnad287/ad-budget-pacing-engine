"""Run in PostgreSQL temporary storage. No persistent index or data changes."""

from statistics import median
from time import perf_counter
from .app.database import engine
from .app.services.pacing import DAY
from .app.services.anomalies import SQL
from datetime import timedelta


def run():
    with engine.begin() as con:
        cur = con.connection.cursor()
        cur.execute(
            "CREATE TEMP TABLE campaigns ON COMMIT DROP AS SELECT i id, (i-1)/5+1 account, 'Fixture' name, 'Search' channel, 500000000 budget FROM generate_series(1,1200) i"
        )
        cur.execute(
            """CREATE TEMP TABLE metrics ON COMMIT DROP AS SELECT c.id campaign,
            date '2026-04-15'-n AS day, (100000000+(n%11)*1000000) cost,
            50+n%13 clicks,1000+n%31 impressions,5+n%3 conversions
            FROM campaigns c CROSS JOIN generate_series(0,89) n"""
        )
        cur.execute("ANALYZE campaigns")
        cur.execute("ANALYZE metrics")
        print(
            "PostgreSQL",
            con.dialect.server_version_info,
            "· 108,000 temporary rows · 5 campaigns/query · 50 warm calls",
        )
        for indexed in (False, True):
            if indexed:
                cur.execute("CREATE UNIQUE INDEX ON metrics(campaign,day)")
                cur.execute("CREATE INDEX ON campaigns(account,id)")
                cur.execute("ANALYZE metrics")
            times = []
            for i in range(55):
                t = perf_counter()
                cur.execute(
                    SQL, (1 + i % 20, DAY - timedelta(days=7), DAY, DAY), prepare=False
                )
                assert len(cur.fetchall()) == 15
                if i >= 5:
                    times.append(1000 * (perf_counter() - t))
            print(
                "Indexed" if indexed else "No indexes",
                f"median {median(times):.3f} ms, p95 {sorted(times)[47]:.3f} ms",
            )


if __name__ == "__main__":
    run()
