"""Compare SQLite plans/timings on a disposable copy; source DB remains read-only."""
import sqlite3, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"data/expense_claims.db"
QUERIES={
 "duplicate": ("SELECT 1 FROM expense_history WHERE lower(vendor)=lower(?) AND invoice_number=? LIMIT 1", ("Green Cafe","HIST-0000001")),
 "employee_day": ("SELECT COALESCE(SUM(amount),0) FROM expense_history WHERE employee_id=? AND expense_date=? AND lower(category)='meal'", ("EMP-001","2026-01-01")),
}
def plan(db, sql, params): return [r[3] for r in db.execute("EXPLAIN QUERY PLAN "+sql,params)]
def timed(db, sql, params):
    start=time.perf_counter()
    for _ in range(30): db.execute(sql,params).fetchone()
    return round((time.perf_counter()-start)*1000/30,3)
def main():
    if not SOURCE.is_file(): raise SystemExit(f"Missing database: {SOURCE}")
    with tempfile.TemporaryDirectory(prefix="expense-plan-") as td:
        dest=Path(td)/"copy.db"
        src=sqlite3.connect(f"file:{SOURCE.as_posix()}?mode=ro",uri=True)
        out=sqlite3.connect(dest); src.backup(out); src.close()
        out.execute("PRAGMA query_only=OFF")
        # Keep all indexes from the existing DB so "before" represents its real schema.
        before={k:(plan(out,*q),timed(out,*q)) for k,q in QUERIES.items()}
        out.execute("CREATE INDEX temp_hist_vendor_invoice ON expense_history(lower(vendor), invoice_number)")
        out.commit()
        after={k:(plan(out,*q),timed(out,*q)) for k,q in QUERIES.items()}
        for key in QUERIES:
            print(key,"before plan:",before[key][0],"avg ms:",before[key][1])
            print(key,"after plan:",after[key][0],"avg ms:",after[key][1])
        out.close()
if __name__=="__main__": main()
