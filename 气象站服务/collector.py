#!/usr/bin/env python3
"""数据采集模拟：Modbus RTU 帧生成/解析、本地缓存、断点续传、入库。"""
import random
import struct
import threading
import time
from datetime import datetime, timedelta

import db

# ---------------------------------------------------------------- Modbus RTU
def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def build_frame(slave, reg, values):
    """功能码 0x03（读保持寄存器），把 2 字节整数写进寄存器区"""
    body = bytes([slave, 0x03]) + struct.pack(">HH", reg, len(values))
    for i, v in enumerate(values):
        body += struct.pack(">H", (int(round(v * 100)) + 65536) % 65536)
    return body + struct.pack("<H", crc16(body))


def parse_frame(frame: bytes):
    """解析帧，校验 CRC，返回 (slave, reg, [值])"""
    if len(frame) < 5:
        raise ValueError("帧太短")
    body, crc = frame[:-2], struct.unpack("<H", frame[-2:])[0]
    if crc16(body) != crc:
        raise ValueError("CRC 校验失败")
    slave, func = body[0], body[1]
    if func != 0x03:
        raise ValueError(f"不支持的功能码 {func:#x}")
    reg, cnt = struct.unpack(">HH", body[2:6])
    vals = []
    for i in range(cnt):
        raw = struct.unpack(">H", body[6 + 2 * i: 8 + 2 * i])[0]
        if raw >= 0x8000:          # 有符号：负值按补码还原
            raw -= 0x10000
        vals.append(raw / 100.0)
    return slave, reg, vals


def hexdump(b: bytes) -> str:
    return " ".join(f"{x:02X}" for x in b)


# ---------------------------------------------------------------- 模拟值
def fake_value(station, element, t):
    """给测站生成一个像样的观测值"""
    frac = (t.hour + t.minute / 60) / 24
    import math
    elev = station["elev"] or 3000
    if element == "rain":
        return round(random.choice([0, 0, 0, 0, 0.2, 0.4, 0.8, 1.6]) * random.random(), 1)
    if element == "stage":
        return round(0.9 + 0.35 * math.sin(2 * math.pi * (frac - 0.15))
                     + random.uniform(-0.05, 0.05), 3)
    if element == "flow":
        st = 0.9 + 0.35 * math.sin(2 * math.pi * (frac - 0.15))
        return round(18 * st ** 1.9 + random.uniform(-1.2, 1.2), 2)
    if element == "temp":
        return round(12 - (elev - 2000) / 190 + 4 * math.sin(2 * math.pi * (frac - 0.25))
                     + random.uniform(-0.5, 0.5), 2)
    if element == "humidity":
        return round(max(20, min(98, random.uniform(45, 80))), 1)
    if element == "wind":
        return round(max(0.2, 3 + random.uniform(-2, 4)), 1)
    if element == "wtemp":
        return round(0.6 + 2.5 * math.sin(2 * math.pi * (frac - 0.3)) + random.uniform(-.3, .3), 1)
    if element == "ph":
        return round(random.uniform(7.4, 8.3), 2)
    if element == "do":
        return round(random.uniform(7.5, 11.5), 2)
    if element == "cod":
        return round(random.uniform(1.2, 3.2), 2)
    if element == "nh3n":
        return round(random.uniform(0.08, 0.45), 3)
    if element == "velocity":
        st = 0.9 + 0.35 * math.sin(2 * math.pi * (frac - 0.15))
        return round(max(0.15, 0.55 * st + random.uniform(-0.06, 0.06)), 3)
    if element == "rain_int":
        r = random.choice([0, 0, 0, 0, 0.2, 0.4, 0.8, 1.6]) * random.random()
        return round(r * 12, 1)                      # 5 min 雨量换算为 mm/h
    if element == "radiation":
        sun = max(0.0, math.sin(math.pi * (frac - 0.25) / 0.5))   # 白天 6:00—18:00
        cloud = 1 - random.uniform(0, 0.35)
        return round(950 * sun * cloud, 1)
    if element == "evap":
        sun = max(0.0, math.sin(math.pi * (frac - 0.25) / 0.5))
        return round(max(0.0, 0.9 * sun + random.uniform(-0.15, 0.15)), 2)
    return 0.0


# ---------------------------------------------------------------- 采集器
class Collector:
    def __init__(self):
        self.online = True          # 网络状态
        self.buffer = []            # 断网缓存
        self.last_frame = ""
        self.last_ts = None
        self.sent = 0               # 累计上送条数
        self.resend = 0             # 累计补传条数
        self.lock = threading.Lock()
        self.stations = []
        try:
            self._load()
        except Exception:
            pass          # 数据库还没建表，bootstrap 时会 reload

    def _load(self):
        con = db.connect()
        self.stations = [dict(r) for r in con.execute(
            "SELECT s.*, GROUP_CONCAT(sensor.element) AS els FROM station s "
            "LEFT JOIN device d ON d.station_code=s.code "
            "LEFT JOIN sensor ON sensor.device_id=d.id GROUP BY s.code")]
        con.close()

    def reload(self):
        self._load()

    # ------------------------------------------------------------ 一次采集
    def tick(self, ts=None, force_rain=None):
        ts = ts or datetime.now()
        ts_str = ts.strftime("%Y-%m-%d %H:%M")
        out = []
        for st in self.stations:
            if st["type"] == "气象站":
                continue      # 气象站由 realtime 模块联网供数，不参与模拟采集
            els = [e for e in (st["els"] or "").split(",") if e]
            if not els:
                continue
            vals = [fake_value(st, e, ts) for e in els]
            if force_rain is not None and "rain" in els:
                vals[els.index("rain")] = force_rain
            frame = build_frame(1, 0x0000, vals)
            self.last_frame = hexdump(frame)
            self.last_ts = ts_str
            try:
                _, _, back = parse_frame(frame)
            except ValueError as e:
                db.log("error", f"{st['code']} 帧解析失败：{e}")
                continue
            for el, v in zip(els, back):
                rec = (st["code"], ts_str, el, v)
                if self.online:
                    self._commit(*rec, source="采集")
                    out.append(rec)
                else:
                    self.buffer.append(rec)
        # 只保留 24 小时数据
        dropped = db.purge_old()
        if dropped:
            db.log("clean", f"清理 {dropped} 条超过 24 小时的观测")
        self.sent += len(out)
        if not self.online and self.buffer:
            db.log("buffer", f"网络中断，缓存 {len(self.buffer)} 条")
        return out

    def _commit(self, code, ts, el, v, source="补传"):
        ok, quality, msg = db.insert_obs(code, ts, el, v, source=source)
        db.check_alarm(code, el, ts, v)
        return ok, quality, msg

    # ------------------------------------------------------------ 断点续传
    def set_online(self, online):
        with self.lock:
            self.online = online
            db.log("net", "网络恢复" if online else "网络中断（模拟）")
            if online:
                return self.flush()
        return 0

    def flush(self):
        """把缓存补传上去，按 (站, 时间, 要素) 去重"""
        n = 0
        for code, ts, el, v in list(self.buffer):
            self._commit(code, ts, el, v, source="补传")
            self.buffer.remove((code, ts, el, v))
            n += 1
        self.resend += n
        if n:
            db.log("resend", f"补传完成，共 {n} 条")
        self.buffer.clear()
        return n

    def status(self):
        return {"online": self.online, "buffered": len(self.buffer),
                "sent": self.sent, "resend": self.resend,
                "last_frame": self.last_frame, "last_ts": self.last_ts}


COLLECTOR = Collector()


def background_loop(interval=60):
    """后台每分钟采集一次"""
    def _run():
        while True:
            try:
                COLLECTOR.tick()
            except Exception as e:
                db.log("error", f"采集异常：{e}")
            time.sleep(interval)
    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return t
