"""Read-only historical date selection for the CP2 monitoring console."""
from calendar import month_name, monthrange
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import sqlite3

MYT = timezone(timedelta(hours=8))
MODES = ("Latest 100", "Today", "Daily", "Monthly", "Custom range")
# Bound memory/report size. The exact number in the selected period is also
# counted, and the UI explicitly discloses any truncation before export.
LIMITS = {"sensor": 10000, "ppe": 2000, "events": 2000, "runs": 2000}
SCHEMA = {
    "sensor": ("sensor_readings", "reading_id", ("reading_id","temperature","humidity","gas_raw","vibration","recorded_at")),
    "ppe": ("ppe_detections","detection_id",("detection_id","compliant_count","violation_count","recorded_at")),
    "events": ("alerts","alert_id",("alert_id","alert_type","severity","message","status","recorded_at")),
    "runs": ("simulation_runs","run_id",("run_id","reading_id","detection_id","alert_id","classification","class_score","inputs_json","explanation_json","recorded_at")),
}

@dataclass(frozen=True)
class Period:
    mode: str
    start: date | None = None
    end: date | None = None

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError("Unknown date period.")
        if self.mode != "Latest 100" and (not self.start or not self.end or self.start > self.end):
            raise ValueError("Choose a complete date range with start on or before end.")

    @property
    def bounds_utc(self):
        if self.mode == "Latest 100":
            return None
        start = datetime.combine(self.start,time.min,MYT).astimezone(timezone.utc)
        end = datetime.combine(self.end+timedelta(days=1),time.min,MYT).astimezone(timezone.utc)
        return start.isoformat(), end.isoformat()

    @property
    def label(self):
        if self.mode == "Latest 100":
            return "Latest 100 records (no date filter)"
        if self.start == self.end:
            return f"{self.mode}: {self.start:%d %b %Y} (MYT)"
        return f"{self.mode}: {self.start:%d %b %Y} to {self.end:%d %b %Y} inclusive (MYT)"


def month_period(year, month):
    return Period("Monthly",date(year,month,1),date(year,month,monthrange(year,month)[1]))


def period_controls(st, key):
    today = datetime.now(MYT).date()
    with st.container(border=True):
        st.markdown("**Date filter**")
        left, right = st.columns([1,2])
        mode = left.selectbox("Period",MODES,key=key+"_period")
        if mode == "Latest 100":
            period = Period(mode)
        elif mode == "Today":
            period = Period(mode,today,today)
        elif mode == "Daily":
            day=right.date_input("Select date",today,max_value=today,key=key+"_day",format="DD/MM/YYYY")
            if not day:
                st.info("Choose a date.")
                return None
            period=Period(mode,day,day)
        elif mode == "Monthly":
            with right:
                a,b=st.columns([2,1])
                month=a.selectbox("Month",list(range(1,13)),index=today.month-1,
                                  format_func=lambda n:month_name[n],key=key+"_month")
                year=b.number_input("Year",min_value=1900,max_value=today.year,value=today.year,
                                    step=1,key=key+"_year")
            period=month_period(int(year),month)
        else:
            days=right.date_input("Date range",(today-timedelta(days=6),today),
                                  max_value=today,key=key+"_range",format="DD/MM/YYYY")
            if not isinstance(days,(tuple,list)) or len(days)!=2 or days[0]>days[1]:
                st.info("Select both the start and end dates.")
                return None
            period=Period(mode,*days)
        st.caption(period.label)
    return period


@dataclass(frozen=True)
class History:
    rows: list
    columns: tuple
    period: Period
    total: int | None
    limit: int

    @property
    def capped(self):
        return self.total is not None and self.total>len(self.rows)

    @property
    def scope(self):
        # Stable as fresh data arrives; the exact snapshot row count is recorded
        # separately by the export helper.
        scope=f"{self.period.label}. Up to {self.limit:,} newest records loaded from the selected dataset."
        if self.capped:
            scope+=" The selected period exceeds the loading limit; this export is not a complete period report."
        return scope

    def show_count(self, st):
        if self.capped:
            st.warning(f"{self.total:,} records in this period. Showing the newest {len(self.rows):,}; exports include only these loaded records. Choose a shorter date range for complete coverage.")
        elif self.total is not None:
            st.caption(f"{len(self.rows):,} records in the selected period.")
        else:
            st.caption(f"{len(self.rows):,} latest records loaded.")


def load_history(path, kind, period, *, test_source=False):
    """Filter the database before applying a size limit; never write to it."""
    table, pk, columns=SCHEMA[kind]
    limit=100 if period.mode=="Latest 100" else LIMITS[kind]
    bounds=period.bounds_utc
    where=""
    params=()
    if bounds:
        # SQLite's julianday understands both the UTC CURRENT_TIMESTAMP format
        # and ISO8601 timestamps with offsets. Unknown dates are excluded.
        where=" WHERE julianday(t.recorded_at)>=julianday(?) AND julianday(t.recorded_at)<julianday(?)"
        params=bounds
    select=", ".join("t."+c for c in columns)
    if test_source and kind in ("sensor","ppe"):
        link=pk
        default="Test telemetry" if kind=="sensor" else "Test record"
        select+=f", COALESCE((SELECT 'Scenario #' || s.run_id FROM simulation_runs s WHERE s.{link}=t.{pk} ORDER BY s.run_id DESC LIMIT 1), '{default}')"
        columns=columns+("source",)
    order=f"ORDER BY julianday(t.recorded_at) DESC, t.{pk} DESC" if bounds else f"ORDER BY t.{pk} DESC"
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,timeout=10)) as conn:
        # Count and results come from one consistent read snapshot.
        conn.execute("BEGIN")
        total=conn.execute(f"SELECT COUNT(*) FROM {table} t"+where,params).fetchone()[0] if bounds else None
        rows=conn.execute(f"SELECT {select} FROM {table} t"+where+" "+order+" LIMIT ?",(*params,limit)).fetchall()
    return History(rows,columns,period,total,limit)
