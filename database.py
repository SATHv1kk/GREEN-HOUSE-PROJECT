"""
SQLite persistence for the Smart Greenhouse: sensor history, events, alerts.
A single shared connection guarded by a lock keeps things simple and safe
for the handful of writer/reader threads in this app.
"""
import os
import sqlite3
import threading
import time

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "greenhouse.db")

_lock = threading.Lock()
_conn = None


def init(db_path=None):
    """Initialise the database (idempotent). Returns the connection."""
    global _conn, DB_PATH
    if db_path:
        DB_PATH = db_path
    with _lock:
        if _conn is not None:
            return _conn
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sensor_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                zone TEXT NOT NULL,
                temperature REAL, humidity REAL, soil_moisture REAL,
                light_lux REAL, co2 REAL, ph REAL, nutrient REAL
            );
            CREATE INDEX IF NOT EXISTS idx_sensor_log_ts ON sensor_log(ts);

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                category TEXT NOT NULL,
                message TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                zone TEXT,
                severity TEXT NOT NULL,
                metric TEXT NOT NULL,
                message TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS harvests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                zone TEXT NOT NULL,
                crop TEXT NOT NULL,
                health_score REAL
            );
            """
        )
        _conn.commit()
        return _conn


def _execute(query, params=()):
    conn = init()
    with _lock:
        cur = conn.execute(query, params)
        conn.commit()
        return cur


def log_sensors(zone, readings, ts=None):
    _execute(
        "INSERT INTO sensor_log (ts, zone, temperature, humidity, soil_moisture,"
        " light_lux, co2, ph, nutrient) VALUES (?,?,?,?,?,?,?,?,?)",
        (
            ts or time.time(), zone,
            readings.get("temperature"), readings.get("humidity"),
            readings.get("soil_moisture"), readings.get("light_lux"),
            readings.get("co2_level"), readings.get("ph_level"),
            readings.get("nutrient_level"),
        ),
    )


def log_event(category, message, ts=None):
    _execute(
        "INSERT INTO events (ts, category, message) VALUES (?,?,?)",
        (ts or time.time(), category, message),
    )


def log_alert(zone, severity, metric, message, ts=None):
    _execute(
        "INSERT INTO alerts (ts, zone, severity, metric, message) VALUES (?,?,?,?,?)",
        (ts or time.time(), zone, severity, metric, message),
    )


def log_harvest(zone, crop, health_score, ts=None):
    _execute(
        "INSERT INTO harvests (ts, zone, crop, health_score) VALUES (?,?,?,?)",
        (ts or time.time(), zone, crop, health_score),
    )


def get_history(minutes=60, zone=None, max_points=300):
    """Return sensor history rows for the past N minutes, thinned to at most
    max_points rows per zone so charts stay light."""
    conn = init()
    since = time.time() - minutes * 60
    query = (
        "SELECT ts, zone, temperature, humidity, soil_moisture, light_lux,"
        " co2, ph, nutrient FROM sensor_log WHERE ts >= ?"
    )
    params = [since]
    if zone:
        query += " AND zone = ?"
        params.append(zone)
    query += " ORDER BY ts ASC"
    with _lock:
        rows = conn.execute(query, params).fetchall()

    # Thin evenly if there are too many points
    by_zone = {}
    for row in rows:
        by_zone.setdefault(row[1], []).append(row)
    result = []
    for zone_rows in by_zone.values():
        if len(zone_rows) > max_points:
            step = len(zone_rows) / max_points
            zone_rows = [zone_rows[int(i * step)] for i in range(max_points)]
        result.extend(zone_rows)
    result.sort(key=lambda r: r[0])

    return [
        {
            "ts": r[0], "zone": r[1], "temperature": r[2], "humidity": r[3],
            "soil_moisture": r[4], "light_lux": r[5], "co2": r[6],
            "ph": r[7], "nutrient": r[8],
        }
        for r in result
    ]


def get_alerts(limit=50):
    conn = init()
    with _lock:
        rows = conn.execute(
            "SELECT ts, zone, severity, metric, message FROM alerts"
            " ORDER BY ts DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [
        {"ts": r[0], "zone": r[1], "severity": r[2], "metric": r[3], "message": r[4]}
        for r in rows
    ]


def get_events(limit=50):
    conn = init()
    with _lock:
        rows = conn.execute(
            "SELECT ts, category, message FROM events ORDER BY ts DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [{"ts": r[0], "category": r[1], "message": r[2]} for r in rows]


def get_harvests(limit=50):
    conn = init()
    with _lock:
        rows = conn.execute(
            "SELECT ts, zone, crop, health_score FROM harvests"
            " ORDER BY ts DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [{"ts": r[0], "zone": r[1], "crop": r[2], "health_score": r[3]} for r in rows]


def export_csv_rows(minutes=1440):
    """Yield CSV lines for the sensor log (for the export endpoint)."""
    conn = init()
    since = time.time() - minutes * 60
    yield "timestamp,zone,temperature,humidity,soil_moisture,light_lux,co2,ph,nutrient\n"
    with _lock:
        rows = conn.execute(
            "SELECT ts, zone, temperature, humidity, soil_moisture, light_lux,"
            " co2, ph, nutrient FROM sensor_log WHERE ts >= ? ORDER BY ts ASC",
            (since,),
        ).fetchall()
    for r in rows:
        yield ",".join("" if v is None else str(v) for v in r) + "\n"
