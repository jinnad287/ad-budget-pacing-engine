from pathlib import Path
from datetime import timedelta

SQL = Path(__file__).with_name("report.sql").read_text()


def scores(db, account, day):
    return (
        db.connection()
        .exec_driver_sql(SQL, (account.id, day - timedelta(days=7), day, day))
        .mappings()
        .all()
    )


def flagged(row, floor):
    return (
        row["samples"] == 7
        and row["z"] is not None
        and abs(row["z"]) > 2.5
        and row["cost"] >= floor
    )
