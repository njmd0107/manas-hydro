#!/usr/bin/env python3
"""测站布设图：雨量站 / 支流流量站 / 干流控制站"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import matplotlib.patheffects as pe
import geopandas as gpd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro, maps

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GPKG = os.path.join(BASE, "vector", "manas_hydro.gpkg")

basin = gpd.read_file(GPKG, layer="basin")
subs = gpd.read_file(GPKG, layer="subbasins")
riv = gpd.read_file(GPKG, layer="streams")
st = gpd.read_file(os.path.join(BASE, "vector", "stations.gpkg"), layer="stations")

b = basin.total_bounds
PAD = 6000
EXT = (b[0] - PAD, b[1] - PAD, b[2] + PAD, b[3] + PAD)

HS, g, _ = hydro.read_raster(os.path.join(BASE, "raster", "basin", "hillshade_30m_basin.tif"))
HS = np.where(HS <= 0, np.nan, HS)

fig, ax, ow = maps.new_fig(EXT)
ax.set_xlim(EXT[0], EXT[2]); ax.set_ylim(EXT[1], EXT[3])

he = (g[0], g[0] + HS.shape[1] * g[1], g[3] + HS.shape[0] * g[5], g[3])
ax.imshow(np.ma.masked_invalid(HS), extent=he, cmap="Greys", vmin=0, vmax=255,
          alpha=0.55, zorder=0)

subs.plot(ax=ax, facecolor="#dfe9f3", alpha=0.55, edgecolor="#888888", lw=0.7, zorder=1)
riv[riv["strahler"] >= 3].plot(ax=ax, color="#6ba3d6", lw=0.7, zorder=2)
basin.plot(ax=ax, facecolor="none", edgecolor="#c00000", lw=1.8, zorder=3)

STYLE = {
    "雨量站":      dict(marker="o", s=110, c="#1f77b4", z=6, off=(11, 9), ha="left", va="bottom"),
    "支流流量站":  dict(marker="s", s=95,  c="#2ca02c", z=7, off=(11, -8),  ha="left",  va="top"),
    "干流控制站":  dict(marker="*", s=330, c="#d62728", z=8, off=(12, 8),   ha="left",  va="bottom"),
}
for t, s in STYLE.items():
    d = st[st["stype"] == t]
    if len(d):
        d.plot(ax=ax, marker=s["marker"], markersize=np.sqrt(s["s"]), color=s["c"],
               edgecolor="k", linewidth=0.6, zorder=s["z"])

for _, r in st.iterrows():
    p = r.geometry
    sx = STYLE[r["stype"]]
    ax.annotate(r["code"], xy=(p.x, p.y), xytext=sx["off"], textcoords="offset points",
                ha=sx["ha"], va=sx["va"], fontsize=7.5, fontweight="bold", zorder=10,
                path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])

leg = [Line2D([0], [0], marker="o", color="w", markerfacecolor="#1f77b4", markeredgecolor="k",
              markersize=9, label=f"雨量站  {len(st[st.stype=='雨量站'])} 处"),
       Line2D([0], [0], marker="s", color="w", markerfacecolor="#2ca02c", markeredgecolor="k",
              markersize=9, label=f"支流流量站  {len(st[st.stype=='支流流量站'])} 处"),
       Line2D([0], [0], marker="*", color="w", markerfacecolor="#d62728", markeredgecolor="k",
              markersize=15, label=f"干流控制站  {len(st[st.stype=='干流控制站'])} 处"),
       Line2D([0], [0], color="#c00000", lw=1.8, label="流域界线"),
       Line2D([0], [0], color="#6ba3d6", lw=1, label="河网（3 级以上）")]
ax.legend(handles=leg, loc="upper left", fontsize=9, framealpha=0.94, edgecolor="k")

ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values():
    s.set_linewidth(1.2)
maps.scalebar(ax, EXT, 10)
maps.north_arrow(ax, EXT)
ax.set_title("玛纳斯河上游流域  水文测站布设图", fontsize=15, fontweight="bold", pad=10)

out = os.path.join(BASE, "图件", "05_测站布设图.png")
fig.savefig(out, dpi=fig.dpi, facecolor="white")
plt.close(fig)
print("已生成", out, f"{os.path.getsize(out)/1e6:.1f} MB")
