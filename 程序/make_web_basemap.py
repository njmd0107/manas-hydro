#!/usr/bin/env python3
"""生成 Web 端一张图底图：晕渲 + 水系 + 子流域边界，并输出经纬度→像素的换算参数。"""
import os, json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import geopandas as gpd
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "气象站服务", "static")
os.makedirs(OUT, exist_ok=True)

GPKG = os.path.join(BASE, "vector", "manas_hydro.gpkg")
basin = gpd.read_file(GPKG, layer="basin")
subs = gpd.read_file(GPKG, layer="subbasins")
riv = gpd.read_file(GPKG, layer="streams").to_crs(32645)

hs, gt, _ = hydro.read_raster(os.path.join(BASE, "raster", "basin", "hillshade_30m_basin.tif"))
dem, _, _ = hydro.read_raster(os.path.join(BASE, "raster", "basin", "dem_30m_basin.tif"))
hs = np.where(hs <= 0, np.nan, hs)
dem = np.where(dem < -1000, np.nan, dem)

b = basin.to_crs(32645).total_bounds
mx = (b[2]-b[0])*0.02; my = (b[3]-b[1])*0.02
b = (b[0]-mx, b[1]-my, b[2]+mx, b[3]+my)

# 经纬度边界（用于前端定位）
from pyproj import Transformer
to_ll = Transformer.from_crs(32645, 4326, always_xy=True)
lon0, lat0 = to_ll.transform(b[0], b[1])
lon1, lat1 = to_ll.transform(b[2], b[3])

W, H = 1800, 1150
fig = plt.figure(figsize=(W / 200, H / 200), dpi=200)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(b[0], b[2]); ax.set_ylim(b[1], b[3])
ax.axis("off")

ext = (gt[0], gt[0] + hs.shape[1] * gt[1], gt[3] + hs.shape[0] * gt[5], gt[3])
from matplotlib.colors import ListedColormap, BoundaryNorm
ax.imshow(np.ma.masked_invalid(hs), extent=ext, cmap="gray", vmin=0, vmax=255,
          alpha=0.62, zorder=0, interpolation="bilinear")
_lv = [2000, 2600, 3200, 3800, 4400, 5200]
_cl = ["#cdd9c0", "#bccfa8", "#d9cfae", "#c8b089", "#a98c68", "#efece4"]
_cmap = ListedColormap(_cl)
_norm = BoundaryNorm(_lv, len(_cl))
ax.imshow(np.ma.masked_invalid(dem), extent=ext, cmap=_cmap, norm=_norm,
          alpha=0.55, zorder=1, interpolation="bilinear")

subs.to_crs(32645).boundary.plot(ax=ax, color="#8a6d3b", lw=0.6, alpha=0.55, zorder=2)
for o, wd, c in ((1, 0.3, "#9ecae1"), (2, 0.45, "#6baed6"), (3, 0.7, "#3182bd"),
                 (4, 1.1, "#1c5f9e"), (5, 1.6, "#0b3d6b"), (6, 2.2, "#062a4d")):
    d = riv[riv.strahler == o]
    if len(d):
        d.plot(ax=ax, color=c, lw=wd, zorder=3 + o)
basin.to_crs(32645).boundary.plot(ax=ax, color="#b00020", lw=1.6, zorder=10)

fig.savefig(os.path.join(OUT, "basemap.png"), dpi=200, facecolor="#101a2b")
plt.close(fig)

json.dump({"lon_min": lon0, "lon_max": lon1, "lat_min": lat0, "lat_max": lat1,
           "width": W, "height": H},
          open(os.path.join(OUT, "map_extent.json"), "w"), indent=1)
print("底图:", os.path.join(OUT, "basemap.png"))
print(f"范围: {lon0:.4f}~{lon1:.4f}E, {lat0:.4f}~{lat1:.4f}N")
