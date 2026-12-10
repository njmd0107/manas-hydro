#!/usr/bin/env python3
"""把控制断面上移到干流中上游，使集水面积落在 1000~2000 km²。"""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro, run_pipeline as rp

TARGET = 1500.0     # 目标集水面积 km²

st = rp.load_state()
dem, W, down, acc2, gt, proj = rp.load_fine()
accf = acc2.ravel().astype(np.float64)
h, w = dem.shape
oi = 370777   # 红山嘴断面（原始出口）

best = None
bestdiff = 1e18
cur = oi
dist = 0.0
while True:
    r, c = divmod(cur, w)
    area = accf[cur] * 900 / 1e6
    d = abs(area - TARGET)
    if 1000.0 <= area <= 2000.0 and d < bestdiff:
        bestdiff = d; best = cur
    if area < 900:
        break
    bj = -1; bbest = -1
    for dr, dc in hydro.D8:
        r2, c2 = r + dr, c + dc
        if 0 <= r2 < h and 0 <= c2 < w:
            j = r2 * w + c2
            if down[j] == cur and accf[j] > bbest:
                bbest, bj = accf[j], j
    if bj < 0:
        break
    rr, cc = divmod(bj, w)
    dist += float(np.hypot((cc - c) * gt[1], (rr - r) * abs(gt[5])))
    cur = bj

if best is None:
    raise SystemExit("未找到目标断面")

r, c = divmod(best, w)
lon, lat = hydro.xy_to_ll(gt[0] + (c + .5) * gt[1], gt[3] + (r + .5) * gt[5])
area = accf[best] * 900 / 1e6
print(f"新断面: 像元({r},{c})  {lon:.4f}E {lat:.4f}N  高程 {dem[r,c]:.0f} m  "
      f"面积 {area:.1f} km²  距原出口 {dist/1000:.1f} km")

st.update(fine_outlet_idx=int(best),
          fine_outlet_xy=[float(gt[0] + (c + .5) * gt[1]), float(gt[3] + (r + .5) * gt[5])],
          fine_area_km2=float(area),
          outlet_lon=round(lon, 5), outlet_lat=round(lat, 5),
          upstream_of_hongshanzui_km=round(dist / 1000, 1))
for k in ("vector_done", "layers_done", "basin_stats"):
    st.pop(k, None)
rp.save_state(st)
print("state 已更新")
