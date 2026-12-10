#!/usr/bin/env python3
"""用汇流矩阵精确定位测站并计算控制面积。

思路：
  支流流量站 —— 从汇口沿支流（在该子流域内的上游分支）上溯约 700 m
  干流控制站 —— 从汇口沿主流下延约 700 m
  控制面积   —— 直接取该像元的汇流累积值 × 900 m²，不再靠排序累加
"""
import os, sys
import numpy as np
import geopandas as gpd
from shapely.geometry import Point
from shapely import contains_xy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro, run_pipeline as rp

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GPKG = os.path.join(BASE, "vector", "manas_hydro.gpkg")

dem, W, down, acc2, gt, proj = rp.load_fine()
h, w = dem.shape
accf = acc2.ravel().astype(np.float64)
CELL = 900.0 / 1e6          # 单像元面积 km²
STEP = 23                   # 700 m / 30 m


def xy_of(i):
    r, c = divmod(int(i), w)
    return gt[0] + (c + .5) * gt[1], gt[3] + (r + .5) * gt[5]


def cell_at(x, y):
    c = int((x - gt[0]) / gt[1]); r = int((y - gt[3]) / gt[5])
    return r * w + c, r, c


def upstream_of(i):
    """返回直接汇入 i 的上游像元列表"""
    r, c = divmod(i, w)
    out = []
    for dr, dc in hydro.D8:
        r2, c2 = r + dr, c + dc
        if 0 <= r2 < h and 0 <= c2 < w:
            j = r2 * w + c2
            if down[j] == i:
                out.append(j)
    return out


# ------------------------------------------------------------------ 出口
oi = int(rp.load_state()["fine_outlet_idx"])
print(f"红山嘴出口像元 {oi}  面积 {accf[oi]*CELL:.1f} km²")

# 上移到 1000–2000 km² 且最接近 1500 的断面
cur, best, bestd = oi, None, 1e18
while True:
    a = accf[cur] * CELL
    if 1000 <= a <= 2000 and abs(a - 1500) < bestd:
        bestd = abs(a - 1500); best = cur
    if a < 900:
        break
    ups = upstream_of(cur)
    if not ups:
        break
    cur = max(ups, key=lambda j: accf[j])
oi = best
x, y = xy_of(oi)
lon, lat = hydro.xy_to_ll(x, y)
print(f"设计断面像元 {oi}  {lon:.4f}E {lat:.4f}N  面积 {accf[oi]*CELL:.1f} km²  高程 {dem.ravel()[oi]:.0f} m")

# ------------------------------------------------------------------ 子流域
subs = gpd.read_file(GPKG, layer="subbasins").to_crs(32645)
polys = {int(r["sub_id"]): r.geometry for _, r in subs.iterrows()}
areas = {int(r["sub_id"]): float(r["area_km2"]) for _, r in subs.iterrows()}

rows = []
for sid in range(1, 7):
    poly = polys[sid]
    # 汇口像元：子流域出口经纬度
    r0 = subs[subs["sub_id"] == sid].iloc[0]
    px, py = hydro.ll_to_xy(r0["outlet_lon"], r0["outlet_lat"])
    jc, _, _ = cell_at(px, py)

    # 雨量站：子流域内离形心最近、且不是河道的地方
    rp = poly.representative_point()
    rows.append(dict(code=f"YL-{sid:02d}", name=f"S{sid} 雨量站", stype="雨量站",
                     sub=f"S{sid}", ctrl_km2=round(areas[sid], 1),
                     geom=Point(rp.x, rp.y)))

    if sid == 6:
        continue

    # 支流站（汇水前）：从汇口沿上游主沟上溯，测的是汇入前的来水
    cur = jc
    for _ in range(STEP):
        ups = upstream_of(cur)
        if not ups:
            break
        cur = max(ups, key=lambda j: accf[j])
    tx, ty = xy_of(cur)
    rows.append(dict(code=f"ZL-{sid:02d}", name=f"S{sid} 汇水前流量站", stype="支流流量站",
                     sub=f"S{sid}", ctrl_km2=round(accf[cur] * CELL, 1),
                     geom=Point(tx, ty)))

    # 干流站：从汇口沿主流下延
    cur = jc
    for _ in range(STEP):
        nxt = int(down[cur])
        if nxt < 0:
            break
        cur = nxt
    mx, my = xy_of(cur)
    rows.append(dict(code=f"DL-{sid:02d}", name=f"S{sid} 汇水后控制站", stype="干流控制站",
                     sub=f"S{sid}", ctrl_km2=round(accf[cur] * CELL, 1),
                     geom=Point(mx, my)))

# 出口控制站
ox, oy = xy_of(oi)
rows.append(dict(code="DL-06", name="K 断面（流域出口）", stype="干流控制站",
                 sub="S6", ctrl_km2=round(accf[oi] * CELL, 1), geom=Point(ox, oy)))

st = gpd.GeoDataFrame(rows, geometry="geom", crs=32645)
st["lon"] = [round(hydro.xy_to_ll(p.x, p.y)[0], 5) for p in st.geometry]
st["lat"] = [round(hydro.xy_to_ll(p.x, p.y)[1], 5) for p in st.geometry]
st["ctrl_km2"] = st["ctrl_km2"].round(1)
st = st[["code", "name", "stype", "sub", "ctrl_km2", "lon", "lat", "geom"]]

out = os.path.join(BASE, "vector", "stations.gpkg")
if os.path.exists(out):
    os.remove(out)
st.to_file(out, layer="stations", driver="GPKG")
st.to_file(os.path.join(BASE, "vector", "shp", "stations.shp"), encoding="utf-8")
st.drop(columns="geom").to_csv(os.path.join(BASE, "统计表", "stations.csv"),
                               index=False, encoding="utf-8-sig")

print(f"\n共 {len(st)} 站：", dict(st["stype"].value_counts()))
print(st[["code", "name", "sub", "ctrl_km2", "lon", "lat"]].sort_values("code").to_string(index=False))
