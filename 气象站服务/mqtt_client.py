"""MQTT 3.1.1 只读订阅客户端（纯标准库实现，不依赖 paho-mqtt）。

用于接入外部 MQTT 平台的雨量计与径流站数据：
    Rain/#    雨量计  RG001~RG070
    Runoff/#  径流站  JL001~JL050
"""
import json
import socket
import struct
import threading
import time

import os

# 连接参数从环境变量读取（避免把账号写进代码仓库）
CONFIG = {
    "host": os.environ.get("MQTT_HOST", ""),
    "port": int(os.environ.get("MQTT_PORT", "1883")),
    "keepalive": 60,
    "channels": [
        {"topic": "Rain/#",
         "user": os.environ.get("MQTT_USER_RAIN", ""),
         "pwd": os.environ.get("MQTT_PWD_RAIN", ""), "kind": "rain"},
        {"topic": "Runoff/#",
         "user": os.environ.get("MQTT_USER_RUNOFF", ""),
         "pwd": os.environ.get("MQTT_PWD_RUNOFF", ""), "kind": "runoff"},
    ],
}


def _enc_len(n):
    out = b""
    while True:
        d = n % 128
        n //= 128
        out += bytes([d | (0x80 if n else 0)])
        if not n:
            return out


def _str(x):
    b = x.encode("utf-8") if isinstance(x, str) else x
    return struct.pack("!H", len(b)) + b


class Channel(threading.Thread):
    """一条订阅通道（一个账号、一组主题）"""

    def __init__(self, cfg, kind, on_message, on_state):
        super().__init__(daemon=True)
        # 通道配置覆盖全局的 host/port/keepalive
        self.cfg = {k: CONFIG[k] for k in ("host", "port", "keepalive")}
        self.cfg.update(cfg)
        self.kind = kind
        self.on_message = on_message
        self.on_state = on_state
        self.sock = None
        self.connected = False
        self.count = 0
        self.last_ts = None
        self._stop = False

    # ---------------------------------------------------------- 组包
    def _connect_pkt(self):
        flags = 0x02 | 0x80 | 0x40           # clean session + user + pwd
        vh = _str("MQTT") + bytes([4, flags]) + struct.pack("!H", self.cfg["keepalive"])
        client_id = f"manas-{self.kind}-{int(time.time()) % 100000}"
        body = vh + _str(client_id) + _str(self.cfg["user"]) + _str(self.cfg["pwd"])
        return b"\x10" + _enc_len(len(body)) + body

    def _subscribe_pkt(self, pid=1):
        body = struct.pack("!H", pid) + _str(self.cfg["topic"]) + bytes([1])
        return b"\x82" + _enc_len(len(body)) + body

    # ---------------------------------------------------------- 收包
    def _read_packet(self):
        h = self.sock.recv(1)
        if not h:
            raise ConnectionError("连接被关闭")
        mult, ln = 1, 0
        while True:
            b = self.sock.recv(1)
            if not b:
                raise ConnectionError("连接被关闭")
            b = b[0]
            ln += (b & 127) * mult
            mult *= 128
            if not (b & 128):
                break
        data = b""
        while len(data) < ln:
            chunk = self.sock.recv(ln - len(data))
            if not chunk:
                raise ConnectionError("连接被关闭")
            data += chunk
        return h[0], data

    # ---------------------------------------------------------- 主循环
    def run(self):
        backoff = 5
        while not self._stop:
            try:
                self.sock = socket.create_connection(
                    (self.cfg["host"], self.cfg["port"]), timeout=15)
                self.sock.settimeout(1.0)
                self.sock.sendall(self._connect_pkt())
                head, data = self._read_packet()
                if (head >> 4) != 2 or not data or data[0] != 0:
                    raise ConnectionError(f"CONNACK 失败 rc={data[0] if data else '?'}")
                self.sock.sendall(self._subscribe_pkt())
                self.connected = True
                self.on_state(self.kind, True, "已连接")
                backoff = 5
                last_ping = time.time()
                while not self._stop:
                    try:
                        head, data = self._read_packet()
                    except socket.timeout:
                        if time.time() - last_ping > 25:
                            self.sock.sendall(b"\xc0\x00")   # PINGREQ
                            last_ping = time.time()
                        continue
                    ptype = head >> 4
                    if ptype == 3:                            # PUBLISH
                        qos = (head >> 1) & 3
                        tl = struct.unpack("!H", data[:2])[0]
                        topic = data[2:2 + tl].decode("utf-8", "ignore")
                        off = 2 + tl
                        if qos:
                            pid = data[off:off + 2]
                            off += 2
                            self.sock.sendall(b"\x40\x02" + pid)   # PUBACK
                        payload = data[off:]
                        self.count += 1
                        self.last_ts = time.strftime("%Y-%m-%d %H:%M:%S")
                        try:
                            self.on_message(self.kind, topic,
                                            json.loads(payload.decode("utf-8", "ignore")))
                        except Exception:
                            pass
                    elif ptype == 13:                         # PINGRESP
                        pass
            except Exception as e:
                if self.connected:
                    self.on_state(self.kind, False, f"断开：{e}")
                self.connected = False
                time.sleep(backoff)
                backoff = min(backoff * 2, 60)
            finally:
                try:
                    if self.sock:
                        self.sock.close()
                except Exception:
                    pass
                self.sock = None

    def stop(self):
        self._stop = True


class Hub:
    """统一管理两条通道，接收到的报文回调给业务层"""

    def __init__(self, on_message, on_state=None):
        self.on_message = on_message
        self.on_state = on_state or (lambda *a: None)
        self.state = {}
        self.channels = []

    def start(self):
        if not CONFIG["host"]:
            print("[mqtt] 未配置 MQTT_HOST，跳过外部平台接入")
            return
        for ch in CONFIG["channels"]:
            c = Channel(ch, ch["kind"], self.on_message, self._state)
            c.start()
            self.channels.append(c)

    def _state(self, kind, ok, msg):
        self.state[kind] = {"ok": ok, "msg": msg,
                            "since": time.strftime("%Y-%m-%d %H:%M:%S")}
        self.on_state(kind, ok, msg)

    def stats(self):
        return [{"kind": c.kind, "topic": c.cfg["topic"],
                 "connected": c.connected, "count": c.count,
                 "last": c.last_ts} for c in self.channels]
