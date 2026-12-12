#!/usr/bin/env python3
"""一次性迁移：为已有数据库补充四个新要素的传感器与 24 小时历史数据。"""
import sys
sys.path.insert(0, ".")
from datetime import datetime, timedelta
import db, collector as C

NEW = {
    "雨量站": [("rain_int", "±5%")],
    "支流流量站": [("velocity", "±2%")],
    "干流控制站": [("velocity", "±2%")],
    "气象站": [("radiation", "±5%"), ("evap", "±0.1 mm")],
}

con = db.connect()
sts = [dict(r) for r in con.execute("SELECT * FROM station")]
added_s, added_o = 0, 0

for st in sts:
    for el, acc in NEW.get(st["type"], []):
        sid = f"{st['code']}-{el}"
        if con.execute("SELECT 1 FROM sensor WHERE id=?", (sid,)).fetchone():
            continue
        d = db.ELEMENTS[el]
        con.execute("INSERT OR REPLACE INTO sensor VALUES(?,?,?,?,?,?,?,?)",
                    (sid, f"RTU-{st['code']}", el, d["unit"], d["lo"], d["hi"], acc, 1.0))
        added_s += 1

        # 补 24 小时历史（5 分钟一条）
        end = datetime.now().replace(second=0, microsecond=0)
        end = end.replace(minute=end.minute - end.minute % 5)
        start = end - timedelta(hours=24)
        t = start
        while t <= end:
            v = C.fake_value(st, el, t)
            con.execute("INSERT OR IGNORE INTO obs(station_code,ts,element,value,quality,source)"
                        " VALUES(?,?,?,?,?,?)",
                        (st["code"], t.strftime("%Y-%m-%d %H:%M"), el, v, "正常", "采集"))
            added_o += 1
            t += timedelta(minutes=5)

con.commit()
con.close()
print(f"新增传感器 {added_s} 条，补写观测 {added_o} 条")
