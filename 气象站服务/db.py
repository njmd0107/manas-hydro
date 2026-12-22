#!/usr/bin/env python3
"""数据库层：建表、初始化、增删改查、质量控制、报警判定。"""
import os
import sqlite3
import json
import random
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(HERE, "data", "hydro.db"))

# 要素定义：单位、量程、5 min 变化上限（用于合理性校验）
ELEMENTS = {
    "rain": dict(unit="mm", lo=0, hi=80, maxjump=40, label="雨量"),
    "stage": dict(unit="m", lo=0, hi=20, maxjump=2.0, label="水位"),
    "flow": dict(unit="m³/s", lo=0, hi=600, maxjump=120, label="流量"),
    "temp": dict(unit="℃", lo=-50, hi=50, maxjump=6, label="气温"),
    "humidity": dict(unit="%", lo=0, hi=100, maxjump=40, label="湿度"),
    "wind": dict(unit="m/s", lo=0, hi=60, maxjump=20, label="风速"),
    "pressure": dict(unit="hPa", lo=500, hi=1100, maxjump=12, label="气压"),
    "visibility": dict(unit="km", lo=0, hi=50, maxjump=25, label="能见度"),
    "wtemp": dict(unit="℃", lo=-5, hi=40, maxjump=8, label="水温"),
    "ph": dict(unit="", lo=5, hi=10, maxjump=1.2, label="pH"),
    "do": dict(unit="mg/L", lo=0, hi=20, maxjump=6, label="溶解氧"),
    "cod": dict(unit="mg/L", lo=0, hi=20, maxjump=6, label="高锰酸盐指数"),
    "nh3n": dict(unit="mg/L", lo=0, hi=5, maxjump=2, label="氨氮"),
    "velocity": dict(unit="m/s", lo=0, hi=8, maxjump=3, label="流速"),
    "rain_int": dict(unit="mm/h", lo=0, hi=80, maxjump=40, label="降雨强度"),
    "radiation": dict(unit="W/m²", lo=0, hi=1300, maxjump=400, label="太阳辐射"),
    "evap": dict(unit="mm/d", lo=0, hi=15, maxjump=3, label="蒸发量"),
}

# 报警阈值（蓝/黄/橙/红）
THRESHOLDS = {
    "rain": [("蓝", 10), ("黄", 20), ("橙", 35), ("红", 50)],
    "stage": [("蓝", 3.0), ("黄", 4.0), ("橙", 5.0), ("红", 6.0)],
    "flow": [("蓝", 60), ("黄", 120), ("橙", 200), ("红", 320)],
}


def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    return con


SCHEMA = """
CREATE TABLE IF NOT EXISTS station(
  code TEXT PRIMARY KEY, name TEXT, type TEXT, lon REAL, lat REAL,
  elev REAL, ctrl_km2 REAL, sub TEXT, install_date TEXT, comm TEXT
);
CREATE TABLE IF NOT EXISTS device(
  id TEXT PRIMARY KEY, station_code TEXT, model TEXT, install_date TEXT, status TEXT
);
CREATE TABLE IF NOT EXISTS sensor(
  id TEXT PRIMARY KEY, device_id TEXT, element TEXT, unit TEXT,
  range_min REAL, range_max REAL, accuracy TEXT, coeff REAL
);
CREATE TABLE IF NOT EXISTS obs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  station_code TEXT, ts TEXT, element TEXT, value REAL,
  quality TEXT, source TEXT,
  UNIQUE(station_code, ts, element)
);
CREATE INDEX IF NOT EXISTS idx_obs ON obs(station_code, element, ts);
CREATE TABLE IF NOT EXISTS alarm(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  station_code TEXT, element TEXT, level TEXT, value REAL, threshold REAL,
  ts TEXT, cleared_ts TEXT, origin TEXT DEFAULT '实测'
);
CREATE INDEX IF NOT EXISTS idx_alarm ON alarm(ts);
CREATE TABLE IF NOT EXISTS syslog(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, kind TEXT, message TEXT
);
CREATE TABLE IF NOT EXISTS threshold(
  element TEXT PRIMARY KEY, blue REAL, yellow REAL, orange REAL, red REAL
);
"""


WQ_VIEW = """
CREATE VIEW IF NOT EXISTS water_quality AS
SELECT station_code, ts,
       MAX(CASE WHEN element='ph'   THEN value END) AS ph,
       MAX(CASE WHEN element='do'   THEN value END) AS "do",
       MAX(CASE WHEN element='cod'  THEN value END) AS cod,
       MAX(CASE WHEN element='nh3n' THEN value END) AS nh3n
FROM obs
WHERE element IN ('ph','do','cod','nh3n')
GROUP BY station_code, ts;
"""


def init():
    con = connect()
    con.executescript(SCHEMA)
    con.commit()
    con.close()


def log(kind, msg):
    con = connect()
    con.execute("INSERT INTO syslog(ts,kind,message) VALUES(?,?,?)",
                (now_str(), kind, msg))
    con.commit(); con.close()


def now_str(dt=None):
    return (dt or datetime.now()).strftime("%Y-%m-%d %H:%M")


# ------------------------------------------------------------ 初始化数据
def load_stations(csv_path):
    import csv
    rows = []
    with open(csv_path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def seed(csv_path, days=1):
    """首次运行：导入测站、设备、传感器，并生成 days 天历史数据（默认 1 天）。"""
    con = connect()
    n = con.execute("SELECT COUNT(*) FROM station").fetchone()[0]
    if n:
        con.close()
        return False

    st = load_stations(csv_path)
    start = datetime.now() - timedelta(days=days)

    def dev_for(code, name, stype, elev):
        con.execute("INSERT OR REPLACE INTO station VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (code, name, stype, lon, lat, elev, ctrl, sub,
                     "2026-11-20", "4G+北斗" if elev > 3200 else "4G"))
        did = f"RTU-{code}"
        con.execute("INSERT OR REPLACE INTO device VALUES(?,?,?,?,?)",
                    (did, code, "HD-RTU100", "2026-11-20", "正常"))
        els = {"雨量站": [("rain", "0.2 mm"), ("rain_int", "±5%")],
               "支流流量站": [("stage", "±3 mm"), ("flow", "±5%"), ("velocity", "±2%")],
               "干流控制站": [("stage", "±3 mm"), ("flow", "±5%"), ("velocity", "±2%")],
               "气象站": [("temp", "±0.2 ℃"), ("humidity", "±3%"), ("wind", "±0.3 m/s"),
                          ("pressure", "±0.3 hPa"), ("visibility", "±10%"),
                          ("radiation", "±5%"), ("evap", "±0.1 mm"),
                          ("rain", "0.2 mm")],
               "水位站": [("stage", "±3 mm"), ("wtemp", "±0.2 ℃")],
               "水质站": [("ph", "±0.1"), ("do", "±0.2 mg/L"),
                          ("cod", "±5%"), ("nh3n", "±5%")]}[stype]
        for el, acc in els:
            d = ELEMENTS[el]
            con.execute("INSERT OR REPLACE INTO sensor VALUES(?,?,?,?,?,?,?,?)",
                        (f"{code}-{el}", did, el, d["unit"], d["lo"], d["hi"], acc, 1.0))

    for r in st:
        code = r["code"]; name = r["name"]; stype = r["stype"]
        lon = float(r["lon"]); lat = float(r["lat"]); sub = r.get("sub", "")
        try:
            ctrl = float(r["ctrl_km2"])
        except Exception:
            ctrl = None
        elev = {"S1": 3343, "S2": 3616, "S3": 3536, "S4": 3455, "S5": 3545,
                "S6": 2974}.get(sub, 3000)
        if code in ("SW-01", "SW-02", "SZ-01"):
            elev = {"SW-01": 2803, "SW-02": 2451, "SZ-01": 2220}[code]
        if code in ("YL-07", "YL-08", "YL-09"):
            elev = {"YL-07": 3517, "YL-08": 3557, "YL-09": 3348}[code]
        if code in ("QX-01", "QX-02", "QX-03"):
            elev = {"QX-01": 2201, "QX-02": 3343, "QX-03": 3617}[code]
        dev_for(code, name, stype, elev)
    # 生成历史观测
    _gen_history(con, start, datetime.now())
    for el, lv in THRESHOLDS.items():
        con.execute("INSERT OR REPLACE INTO threshold VALUES(?,?,?,?,?)",
                    (el, lv[0][1], lv[1][1], lv[2][1], lv[3][1]))
    # 演示用告警：3 条历史 + 1 条当前未解除
    demo = [
        ("DL-05", "stage", "橙", 5.12, 5.00, 0, True),
    ]
    for code, el, lv, val, thr, days_ago, active in demo:
        t = (datetime.now() - timedelta(days=days_ago)).replace(minute=20, second=0, microsecond=0)
        cleared = None if active else (t + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M")
        con.execute("INSERT INTO alarm(station_code,element,level,value,threshold,ts,cleared_ts,origin) "
                    "VALUES(?,?,?,?,?,?,?,'演示')",
                    (code, el, lv, val, thr, t.strftime("%Y-%m-%d %H:%M"), cleared))

    con.commit()
    con.close()
    log("init", f"初始化完成：{len(st)+3} 个测站，{days} 天历史数据")
    return True


def _gen_history(con, start, end):
    random.seed(20261201)
    stations = con.execute("SELECT code,type,elev FROM station").fetchall()
    t = start.replace(minute=0, second=0, microsecond=0)
    while t <= end:
        frac = (t.hour + t.minute / 60) / 24
        for s in stations:
            code, stype, elev = s["code"], s["type"], s["elev"]
            if stype == "雨量站":
                v = 0.0
                if random.random() < 0.10:
                    v = round(random.choice([0.2, 0.2, 0.4, 0.6, 1.2, 2.4, 3.6]), 1)
                _put(con, code, t, "rain", v, "正常", "历史")
            elif stype == "水位站":
                base = 0.9 + 0.35 * math_sin(frac)
                stage = round(base + random.uniform(-0.05, 0.05), 3)
                _put(con, code, t, "stage", stage, "正常", "历史")
                _put(con, code, t, "wtemp",
                     round(0.6 + 2.5 * math_sin(frac - 0.3) + random.uniform(-.3, .3), 1),
                     "正常", "历史")
            elif stype == "水质站":
                _put(con, code, t, "ph", round(random.uniform(7.4, 8.3), 2), "正常", "历史")
                _put(con, code, t, "do", round(random.uniform(7.5, 11.5), 2), "正常", "历史")
                _put(con, code, t, "cod", round(random.uniform(1.2, 3.2), 2), "正常", "历史")
                _put(con, code, t, "nh3n", round(random.uniform(0.08, 0.45), 3), "正常", "历史")
            elif stype in ("支流流量站", "干流控制站"):
                base = 0.9 + 0.35 * math_sin(frac)
                stage = round(base + random.uniform(-0.06, 0.06), 3)
                flow = round(max(0.5, 18 * stage ** 1.9 + random.uniform(-1.5, 1.5)), 2)
                _put(con, code, t, "stage", stage, "正常", "历史")
                _put(con, code, t, "flow", flow, "正常", "历史")
            else:
                # 12 月山区实况量级（-8～-1 ℃），与联网实测值衔接
                temp = round(-4 - (elev - 2200) / 900 + 3 * math_sin(frac - 0.25)
                             + random.uniform(-0.4, 0.4), 1)
                hum = max(20, min(98, round(55 + 18 * math_sin(frac + 0.5) - temp
                                            + random.uniform(-4, 4))))
                wind = round(max(0.2, 3 + 2 * math_sin(frac) + random.uniform(-1, 1)), 1)
                _put(con, code, t, "temp", temp, "正常", "历史")
                _put(con, code, t, "humidity", hum, "正常", "历史")
                _put(con, code, t, "wind", wind, "正常", "历史")
        t += timedelta(minutes=30)


USER_SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    username   TEXT PRIMARY KEY,
    pwd_hash   TEXT NOT NULL,
    salt       TEXT NOT NULL,
    display    TEXT,
    role       TEXT DEFAULT 'viewer',
    active     INTEGER DEFAULT 1,
    created    TEXT,
    last_login TEXT
);
"""

EXT_SCHEMA = """
CREATE TABLE IF NOT EXISTS ext_station(
    station_id TEXT PRIMARY KEY,
    kind       TEXT,
    last_ts    TEXT,
    last_seen  TEXT,
    msg_count  INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ext_obs(
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    station_id TEXT,
    ts         TEXT,
    element    TEXT,
    value      REAL,
    UNIQUE(station_id, ts, element)
);
CREATE INDEX IF NOT EXISTS ix_ext_obs_ts ON ext_obs(ts);
"""

RETENTION_HOURS = 24


def init_wq_view():
    """水质指标以视图形式从原始观测表派生"""
    con = connect()
    con.executescript(WQ_VIEW)
    con.commit()
    con.close()


def _hash(pwd, salt):
    import hashlib
    return hashlib.pbkdf2_hmac("sha256", pwd.encode(), bytes.fromhex(salt), 120000).hex()


def init_users():
    """建用户表；首次运行时写入默认管理员"""
    con = connect()
    con.executescript(USER_SCHEMA)
    n = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if not n:
        import os as _os
        salt = _os.urandom(16).hex()
        con.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?,?)",
                    ("MNSsystem", _hash("MNS123", salt), salt, "系统管理员", "admin", 1,
                     now_str(), None))
    con.commit()
    con.close()


def users():
    con = connect()
    rows = [dict(r) for r in con.execute(
        "SELECT username, display, role, active, created, last_login "
        "FROM users ORDER BY username")]
    con.close()
    return rows


def user(code):
    con = connect()
    r = con.execute("SELECT * FROM users WHERE username=?", (code,)).fetchone()
    con.close()
    return dict(r) if r else None


def check_login(username, pwd):
    u = user(username)
    if not u or not u["active"]:
        return None
    if _hash(pwd, u["salt"]) != u["pwd_hash"]:
        return None
    con = connect()
    con.execute("UPDATE users SET last_login=? WHERE username=?", (now_str(), username))
    con.commit()
    con.close()
    return u


def add_user(username, pwd, display, role):
    import os as _os
    if user(username):
        return False, "用户已存在"
    salt = _os.urandom(16).hex()
    con = connect()
    con.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?,?)",
                (username, _hash(pwd, salt), salt, display, role, 1, now_str(), None))
    con.commit()
    con.close()
    return True, "已添加"


def set_password(username, pwd):
    import os as _os
    salt = _os.urandom(16).hex()
    con = connect()
    con.execute("UPDATE users SET pwd_hash=?, salt=? WHERE username=?",
                (_hash(pwd, salt), salt, username))
    con.commit()
    con.close()


def set_active(username, active):
    con = connect()
    con.execute("UPDATE users SET active=? WHERE username=?", (1 if active else 0, username))
    con.commit()
    con.close()


def set_role(username, role):
    con = connect()
    con.execute("UPDATE users SET role=? WHERE username=?", (role, username))
    con.commit()
    con.close()


def del_user(username):
    con = connect()
    con.execute("DELETE FROM users WHERE username=?", (username,))
    con.commit()
    con.close()


def init_ext():
    """建立外部 MQTT 数据表"""
    con = connect()
    con.executescript(EXT_SCHEMA)
    con.commit()
    con.close()


_EXT_MAP = {
    "rain": [("rainfallMm", "rain"), ("rainfallDailyMm", "rain_day"),
             ("intensityMmH", "rain_int"), ("raining", "raining")],
    "runoff": [("waterLevelM", "stage"), ("flowVelocityMs", "velocity"),
               ("crossSectionM2", "area"), ("dischargeM3s", "flow")],
}


def save_ext(kind, msg):
    """保存一条 MQTT 报文，返回 (站号, 写入条数)"""
    sid = msg.get("stationId")
    if not sid:
        return None, 0
    ts = (msg.get("time") or "")[:19].replace("T", " ")
    if len(ts) != 19:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    con = connect()
    n = 0
    for src, el in _EXT_MAP.get(kind, []):
        v = msg.get(src)
        if v is None:
            continue
        if isinstance(v, bool):
            v = 1.0 if v else 0.0
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        cur = con.execute(
            "INSERT OR IGNORE INTO ext_obs(station_id,ts,element,value) VALUES(?,?,?,?)",
            (sid, ts, el, v))
        n += cur.rowcount
    con.execute("""INSERT INTO ext_station(station_id,kind,last_ts,last_seen,msg_count)
                   VALUES(?,?,?,?,1)
                   ON CONFLICT(station_id) DO UPDATE SET
                     last_ts=excluded.last_ts, last_seen=excluded.last_seen,
                     msg_count=msg_count+1""", (sid, kind, ts, now))
    con.commit()
    con.close()
    return sid, n


def ext_summary():
    """外部接入概况：通道数、站点数、最后接收时间"""
    con = connect()
    rows = con.execute("""SELECT kind, COUNT(*), MAX(last_seen) FROM ext_station
                          GROUP BY kind""").fetchall()
    con.close()
    return {r[0]: {"stations": r[1], "last": r[2]} for r in rows}


def ext_stations(limit=200):
    """外部站点最新值"""
    con = connect()
    out = []
    for r in con.execute("""SELECT station_id, kind, last_ts, last_seen, msg_count
                            FROM ext_station ORDER BY kind, station_id LIMIT ?""", (limit,)):
        sid, kind, last_ts, last_seen, cnt = r
        vals = {}
        for el, v in con.execute("""SELECT element, value FROM ext_obs
                                    WHERE station_id=? AND ts=?
                                    """, (sid, last_ts)):
            vals[el] = v
        out.append({"id": sid, "kind": kind, "ts": last_ts,
                    "seen": last_seen, "count": cnt, "vals": vals})
    con.close()
    return out


def ext_series(sid, element, hours=24):
    con = connect()
    since = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M")
    rows = con.execute("""SELECT ts, value FROM ext_obs
                          WHERE station_id=? AND element=? AND ts>=?
                          ORDER BY ts""", (sid, element, since)).fetchall()
    con.close()
    return rows


def purge_old(hours=RETENTION_HOURS):
    """只保留最近 hours 小时的观测数据，其余删除。返回删除条数。"""
    con = connect()
    cutoff = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M")
    n = con.execute("DELETE FROM obs WHERE ts < ?", (cutoff,)).rowcount
    con.execute("DELETE FROM ext_obs WHERE ts < ?", (cutoff,))
    if n:
        con.execute("DELETE FROM syslog WHERE ts < ?", (cutoff,))
    con.commit()
    con.close()
    return n


def math_sin(x):
    import math
    return math.sin(2 * 3.14159265 * x)


def _put(con, station, ts, element, value, quality, source):
    try:
        con.execute("INSERT INTO obs(station_code,ts,element,value,quality,source) "
                    "VALUES(?,?,?,?,?,?)",
                    (station, ts.strftime("%Y-%m-%d %H:%M"), element, value, quality, source))
    except sqlite3.IntegrityError:
        pass


# ------------------------------------------------------------ 写入 + 质控
def insert_obs(station, ts, element, value, source="采集"):
    """写入一条观测，带量程与跳变校验，返回 (ok, quality, msg)"""
    d = ELEMENTS[element]
    quality = "正常"
    msg = ""
    if value is None:
        quality = "缺测"
    elif not (d["lo"] <= value <= d["hi"]):
        quality = "异常"
        msg = f"超量程 {value}"
    else:
        con = connect()
        prev = con.execute(
            "SELECT value,ts FROM obs WHERE station_code=? AND element=? AND ts<? "
            "ORDER BY ts DESC LIMIT 1", (station, element, ts)).fetchone()
        con.close()
        if prev is not None and abs(value - prev["value"]) > d["maxjump"]:
            quality = "可疑"
            msg = f"较上值 {prev['value']} 跳变 {value - prev['value']:+.2f}"

    con = connect()
    try:
        con.execute("INSERT OR REPLACE INTO obs(station_code,ts,element,value,quality,source) "
                    "VALUES(?,?,?,?,?,?)", (station, ts, element, value, quality, source))
        con.commit()
    finally:
        con.close()
    if quality != "正常":
        log("qc", f"{station} {element} {quality} {msg}")
    return True, quality, msg


LEVEL_COL = {"蓝": "blue", "黄": "yellow", "橙": "orange", "红": "red"}


def check_alarm(station, element, ts, value):
    """按阈值判定报警，返回级别或 None"""
    if element not in THRESHOLDS:
        return None
    con = connect()
    row = con.execute("SELECT * FROM threshold WHERE element=?", (element,)).fetchone()
    con.close()
    if not row:
        return None
    level = None
    thr = None
    for lv in ("红", "橙", "黄", "蓝"):
        if value is not None and value >= row[LEVEL_COL[lv]]:
            level, thr = lv, row[LEVEL_COL[lv]]
            break
    if level is None:
        return None
    con = connect()
    active = con.execute(
        "SELECT id,level FROM alarm WHERE station_code=? AND element=? AND cleared_ts IS NULL "
        "ORDER BY id DESC LIMIT 1", (station, element)).fetchone()
    if active and active["level"] == level:
        con.close()
        return None
    if active:
        con.execute("UPDATE alarm SET cleared_ts=? WHERE id=?", (ts, active["id"]))
    con.execute("INSERT INTO alarm(station_code,element,level,value,threshold,ts,origin) "
                "VALUES(?,?,?,?,?,?, '实测')",
                (station, element, level, value, thr, ts))
    con.commit(); con.close()
    return level


def clear_alarms(ts=None):
    con = connect()
    con.execute("UPDATE alarm SET cleared_ts=? WHERE cleared_ts IS NULL",
                (ts or now_str(),))
    con.commit(); con.close()


# ------------------------------------------------------------ 查询
def stations():
    con = connect()
    rows = [dict(r) for r in con.execute(
        "SELECT s.*, (SELECT MAX(ts) FROM obs o WHERE o.station_code=s.code) AS last_ts "
        "FROM station s ORDER BY s.code")]
    con.close()
    return rows


def station(code):
    con = connect()
    r = con.execute("SELECT * FROM station WHERE code=?", (code,)).fetchone()
    con.close()
    return dict(r) if r else None


def devices(code):
    con = connect()
    rows = [dict(r) for r in con.execute(
        "SELECT d.*, GROUP_CONCAT(s.element) AS els FROM device d "
        "LEFT JOIN sensor s ON s.device_id=d.id WHERE d.station_code=? GROUP BY d.id", (code,))]
    con.close()
    return rows


def sensors(code):
    con = connect()
    rows = [dict(r) for r in con.execute(
        "SELECT s.*, d.model, d.install_date, d.status FROM sensor s "
        "JOIN device d ON d.id=s.device_id WHERE d.station_code=? ORDER BY s.element", (code,))]
    con.close()
    return rows


def latest(code=None, element=None):
    """每站每要素最新一条"""
    q = ("SELECT o.* FROM obs o JOIN (SELECT station_code,element,MAX(ts) m FROM obs "
         "WHERE 1=1")
    args = []
    if code:
        q += " AND station_code=?"; args.append(code)
    if element:
        q += " AND element=?"; args.append(element)
    q += " GROUP BY station_code,element) x ON o.station_code=x.station_code "
    q += "AND o.element=x.element AND o.ts=x.m"
    con = connect()
    rows = [dict(r) for r in con.execute(q, args)]
    con.close()
    return rows


def query_obs(code=None, element=None, t1=None, t2=None, limit=300):
    """组合条件查询观测数据，返回 (明细, 统计)"""
    where = ["1=1"]
    args = []
    if code:
        where.append("station_code=?"); args.append(code)
    if element:
        where.append("element=?"); args.append(element)
    if t1:
        where.append("ts>=?"); args.append(t1)
    if t2:
        where.append("ts<=?"); args.append(t2)
    w = " AND ".join(where)
    con = connect()
    st = con.execute(f"SELECT COUNT(*), MIN(value), MAX(value), AVG(value) FROM obs WHERE {w}",
                     args).fetchone()
    rows = [dict(r) for r in con.execute(
        f"SELECT station_code, ts, element, value, quality, source FROM obs "
        f"WHERE {w} ORDER BY ts DESC LIMIT ?", args + [limit])]
    con.close()
    stats = {"n": st[0] or 0, "min": st[1], "max": st[2], "avg": st[3]}
    return rows, stats


def series(code, element, hours=24):
    since = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M")
    con = connect()
    rows = [dict(r) for r in con.execute(
        "SELECT ts,value,quality FROM obs WHERE station_code=? AND element=? AND ts>=? "
        "ORDER BY ts", (code, element, since))]
    con.close()
    return rows


def init_demo_alarms():
    """首次运行时补一批近 7 天的演示告警，供统计页展示（origin='演示'）"""
    con = connect()
    n = con.execute("SELECT COUNT(*) FROM alarm").fetchone()[0]
    if n >= 5:
        con.close()
        return 0
    import random
    sts = [dict(r) for r in con.execute(
        "SELECT code, name, type FROM station WHERE type IN "
        "('支流流量站','干流控制站','水位站','雨量站')")]
    if not sts:                       # 测站尚未导入（全新数据库）时跳过
        con.close()
        return 0
    th = {r["element"]: dict(r) for r in con.execute("SELECT * FROM threshold")}
    add = 0
    for i in range(16):
        st = random.choice(sts)
        el = "rain" if st["type"] == "雨量站" else "stage"
        t = th.get(el)
        if not t:
            continue
        lv, key = random.choice([("蓝", "blue"), ("黄", "yellow"), ("橙", "orange"), ("红", "red")])
        val = round((t[key] or 1) * random.uniform(1.01, 1.25), 2)
        ts = (datetime.now() - timedelta(days=random.randint(0, 6),
                                        hours=random.randint(0, 20))).strftime("%Y-%m-%d %H:%M")
        cleared = None
        if random.random() < 0.65:
            cleared = (datetime.strptime(ts, "%Y-%m-%d %H:%M")
                       + timedelta(hours=random.randint(1, 6))).strftime("%Y-%m-%d %H:%M")
        con.execute("INSERT INTO alarm(station_code,element,level,value,threshold,ts,"
                    "cleared_ts,origin) VALUES(?,?,?,?,?,?,?,?)",
                    (st["code"], el, lv, val, t[key], ts, cleared, "演示"))
        add += 1
    con.commit()
    con.close()
    return add


def alarm_stats(days=7):
    """告警统计：按级别、按站点、按日"""
    con = connect()
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M")
    by_level = con.execute(
        "SELECT level, COUNT(*) FROM alarm WHERE ts>=? GROUP BY level", (since,)).fetchall()
    by_station = con.execute(
        "SELECT a.station_code, s.name, COUNT(*) c FROM alarm a "
        "LEFT JOIN station s ON s.code=a.station_code "
        "WHERE a.ts>=? GROUP BY a.station_code ORDER BY c DESC LIMIT 10", (since,)).fetchall()
    by_day = con.execute(
        "SELECT substr(ts,1,10) d, COUNT(*) FROM alarm WHERE ts>=? GROUP BY d ORDER BY d",
        (since,)).fetchall()
    total = con.execute("SELECT COUNT(*) FROM alarm WHERE ts>=?", (since,)).fetchone()[0]
    active = con.execute("SELECT COUNT(*) FROM alarm WHERE cleared_ts IS NULL").fetchone()[0]
    con.close()
    return {"total": total, "active": active,
            "by_level": dict(by_level), "by_station": by_station, "by_day": by_day, "days": days}


def alerts(active_only=False, limit=200):
    q = ("SELECT a.*, s.name FROM alarm a LEFT JOIN station s ON s.code=a.station_code ")
    if active_only:
        q += "WHERE a.cleared_ts IS NULL "
    q += "ORDER BY a.ts DESC LIMIT ?"
    con = connect()
    rows = [dict(r) for r in con.execute(q, (limit,))]
    con.close()
    return rows


def recent_logs(limit=40):
    con = connect()
    rows = [dict(r) for r in con.execute(
        "SELECT * FROM syslog ORDER BY id DESC LIMIT ?", (limit,))]
    con.close()
    return rows


def export_rows(stations_sel, elements, t1, t2):
    q = "SELECT station_code,ts,element,value,quality FROM obs WHERE ts>=? AND ts<=?"
    args = [t1, t2]
    if stations_sel:
        q += " AND station_code IN (%s)" % ",".join("?" * len(stations_sel))
        args += stations_sel
    if elements:
        q += " AND element IN (%s)" % ",".join("?" * len(elements))
        args += elements
    q += " ORDER BY ts, station_code"
    con = connect()
    rows = [tuple(r) for r in con.execute(q, args)]
    con.close()
    return rows


def thresholds():
    con = connect()
    rows = {r["element"]: dict(r) for r in con.execute("SELECT * FROM threshold")}
    con.close()
    return rows


def set_threshold(element, blue, yellow, orange, red):
    con = connect()
    con.execute("INSERT OR REPLACE INTO threshold VALUES(?,?,?,?,?)",
                (element, blue, yellow, orange, red))
    con.commit(); con.close()
