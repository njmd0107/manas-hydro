#!/usr/bin/env python3
"""联网实时数据源：和风天气（优先）+ wttr.in（备用）。

只为 3 个气象站取数——水文要素（水位、流量、雨量）没有公开接口，
仍由采集器模拟，页面上会分别标注数据来源。
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.parse
import urllib.request
from datetime import datetime

import db

QW_KEY = os.environ.get("QWEATHER_KEY", "").strip()
QW_HOST = os.environ.get("QWEATHER_HOST", "").strip()

WIND_ZH = {"N": "北风", "NNE": "北东北风", "NE": "东北风", "ENE": "东东北风",
           "E": "东风", "ESE": "东东南风", "SE": "东南风", "SSE": "南东南风",
           "S": "南风", "SSW": "南西南风", "SW": "西南风", "WSW": "西西南风",
           "W": "西风", "WNW": "西西北风", "NW": "西北风", "NNW": "北西北风"}
DESC_ZH = {"sunny": "晴", "clear": "晴", "partly cloudy": "多云", "cloudy": "多云",
           "overcast": "阴", "mist": "薄雾", "fog": "雾", "haze": "霾",
           "patchy rain nearby": "局部有雨", "light rain": "小雨", "moderate rain": "中雨",
           "heavy rain": "大雨", "light snow": "小雪", "moderate snow": "中雪",
           "heavy snow": "大雪", "blizzard": "暴雪", "light drizzle": "毛毛雨",
           "patchy snow nearby": "局部有雪", "thundery outbreaks possible": "雷阵雨"}

LAST = {"ts": None, "source": None, "ok": False, "detail": ""}

# 缓存：一分钟内重复请求直接复用上次结果，不打接口
MIN_INTERVAL = int(os.environ.get("RT_INTERVAL", "60"))
_last_fetch = 0.0
_fail_count = 0


def _get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": "manas-hydro/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def from_wttr(lat, lon):
    url = f"https://wttr.in/{lat:.4f},{lon:.4f}?format=j1&lang=zh"
    d = json.loads(_get(url).decode("utf-8"))
    c = d["current_condition"][0]
    desc = ((c.get("weatherDesc") or [{}])[0].get("value") or "").strip()
    return {
        "temp": float(c.get("temp_C", 0)),
        "humidity": float(c.get("humidity", 0)),
        "wind": round(float(c.get("windspeedKmph", 0)) / 3.6, 1),
        "pressure": float(c.get("pressure", 0)),
        "visibility": float(c.get("visibility", 0)),
        "rain": float(c.get("precipMM", 0)),
        "winddir": WIND_ZH.get(c.get("winddir16Point", ""), c.get("winddir16Point", "")),
        "text": DESC_ZH.get(desc.lower(), desc),
        "_source": "wttr.in",
    }


def from_qweather(lat, lon):
    if not (QW_KEY and QW_HOST):
        raise RuntimeError("未配置和风天气")
    qs = urllib.parse.urlencode({"location": f"{lon:.4f},{lat:.4f}", "key": QW_KEY,
                                 "lang": "zh", "unit": "m"})
    url = f"https://{QW_HOST}/v7/weather/now?{qs}"
    d = json.loads(_get(url).decode("utf-8"))
    if d.get("code") != "200":
        raise RuntimeError(f"和风返回 {d.get('code')}")
    n = d["now"]
    return {
        "temp": float(n.get("temp", 0)),
        "humidity": float(n.get("humidity", 0)),
        "wind": round(float(n.get("windSpeed", 0)) / 3.6, 1),
        "pressure": float(n.get("pressure", 0)),
        "visibility": float(n.get("vis", 0)),
        "rain": float(n.get("precip", 0)),
        "winddir": n.get("windDir", ""),
        "text": n.get("text", ""),
        "_source": "和风天气",
    }


def refresh(force=False):
    """拉取气象站实时数据并入库，返回成功条数。

    一分钟内重复调用直接返回缓存，不请求接口；force=True 可强制刷新。
    """
    global _last_fetch, _fail_count
    now = time.time()
    if not force and (now - _last_fetch) < MIN_INTERVAL:
        LAST["cached"] = True
        return 0
    if not force and _fail_count >= 3 and (now - _last_fetch) < MIN_INTERVAL * 5:
        LAST["cached"] = True
        return 0        # 连续失败后拉长到 5 分钟再试，避免被限流
    LAST["cached"] = False
    sts = [s for s in db.stations() if s["type"] == "气象站"]
    if not sts:
        return 0
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    def _one(s):
        for fn, name in ((from_qweather, "和风天气"), (from_wttr, "wttr.in")):
            try:
                return s, fn(s["lat"], s["lon"]), None
            except Exception as e:
                err = f"{name}: {e}"
        return s, None, err

    ok, src, detail = 0, None, ""
    with ThreadPoolExecutor(max_workers=len(sts) or 1) as ex:
        results = list(ex.map(_one, sts))
    for s, data, err in results:
        if err:
            detail = err
        if not data:
            continue
        src = src or data["_source"]
        for el in ("temp", "humidity", "wind", "pressure", "visibility", "rain"):
            v = data.get(el)
            if v is None:
                continue
            db.insert_obs(s["code"], ts, el, v, source="联网")
            db.check_alarm(s["code"], el, ts, v)
        ok += 1
    if ok:
        _last_fetch = time.time()
        _fail_count = 0
    else:
        _fail_count += 1
    LAST.update(ts=ts, source=src, ok=ok > 0, detail=detail if not ok else "")
    if ok:
        db.log("net", f"实时数据更新：{ok} 个气象站（{src}）")
    else:
        db.log("net", f"实时数据获取失败：{detail}")
    return ok


def status():
    return dict(LAST)
