#!/usr/bin/env python3
"""按老师规则布设测站：
   雨量站  —— 每个子流域 1 个
   支流流量站 —— 每条支流 1 个，布在汇入主流处（汇口上游 700 m）
   干流控制站 —— 每个汇水节点 1 个，布在汇水后（下游 700 m）
"""
import os, sys
import numpy as np
import geopandas as gpd
from shapely.geometry import Point
from shapely.ops import nearest_points

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GPKG = os.path.join(BASE, "vector", "manas_hydro.gpkg")

subs = gpd.read_file(GPKG, layer="subbasins").to_crs(32645)
riv = gpd.read_file(GPKG, layer="streams").to_crs(32645)
main_m = riv[riv["strahler"] >= 5].geometry.union_all()
all_m = riv[riv["strahler"] >= 3].geometry.union_all()

ol = Point(*hydro.ll_to_xy(85.78341, 43.45052))       # 出口 K 断面
GAP = 700.0


def snap(pt, net, tol=1500.0):
    q = nearest_points(net, pt)[0]
    return q if q.distance(pt) <= tol else pt


def unit(a, b):
    v = np.array([b.x - a.x, b.y - a.y], float)
    n = np.linalg.norm(v)
    return v / n if n else np.array([0.0, 0.0])


# ---- 先把 6 个子流域出口按离出口远近排序，用于累加控制面积 ----
recs = []
for _, r in subs.iterrows():
    sid = int(r["sub_id"])
    p = Point(*hydro.ll_to_xy(r["outlet_lon"], r["outlet_lat"]))
    recs.append(dict(sid=sid, p=p, area=float(r["area_km2"]),
                     c=r.geometry.representative_point(), d=p.distance(ol)))
recs.sort(key=lambda x: -x["d"])          # 从上游到下游

cum = 0.0
for r in recs:
    cum += r["area"]
    r["cum"] = cum

rows = []
for r in recs:
    sid, p, c = r["sid"], r["p"], r["c"]
    # 雨量站
    rows.append(dict(code=f"YL-{sid:02d}", name=f"S{sid} 雨量站", stype="雨量站",
                     sub=f"S{sid}", ctrl_km2=r["area"], geom=c))
    # 支流流量站：汇口上游（S6 为出口子流域，不设支流站）
    if sid != 6:
        tp = Point(p.x + GAP * unit(p, c)[0], p.y + GAP * unit(p, c)[1])
        rows.append(dict(code=f"ZL-{sid:02d}", name=f"S{sid} 支流流量站", stype="支流流量站",
                         sub=f"S{sid}", ctrl_km2=r["area"], geom=tp))
    # 干流控制站：汇水后（出口断面单独一条）
    if sid != 6:
        raw = Point(p.x + GAP * unit(p, ol)[0], p.y + GAP * unit(p, ol)[1])
        q = nearest_points(all_m, raw)[0]            # 吸附到最近河道
        mp = q if (q.distance(raw) <= 900 and q.distance(p) >= 300) else raw
        rows.append(dict(code=f"DL-{sid:02d}", name=f"S{sid} 汇口干流站", stype="干流控制站",
                         sub=f"S{sid}", ctrl_km2=r["cum"], geom=mp))

rows.append(dict(code="DL-06", name="K 断面（流域出口）", stype="干流控制站",
                 sub="S6", ctrl_km2=float(subs["area_km2"].sum()), geom=ol))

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

print(f"共 {len(st)} 个站点：", dict(st["stype"].value_counts()))
print(st[["code", "name", "stype", "sub", "ctrl_km2", "lon", "lat"]].to_string(index=False))
