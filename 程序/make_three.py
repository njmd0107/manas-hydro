#!/usr/bin/env python3
"""按要求输出三种图：01 流域·子流域·流网图 / 02 地形图 / 03 卫星影像图"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import matplotlib.patheffects as pe
import geopandas as gpd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro, maps

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GPKG = os.path.join(BASE, "vector", "manas_hydro.gpkg")
RD = os.path.join(BASE, "raster", "basin")
MDIR = os.path.join(BASE, "图件")

basin = gpd.read_file(GPKG, layer="basin")
subs = gpd.read_file(GPKG, layer="subbasins")
riv = gpd.read_file(GPKG, layer="streams")
pts = gpd.read_file(GPKG, layer="points")
b = basin.total_bounds
PAD = 9000
EXT = (b[0] - PAD, b[1] - PAD, b[2] + PAD, b[3] + PAD)

DEM, DGT, _ = hydro.read_raster(os.path.join(RD, "dem_30m_basin.tif"))
SLP, _, _ = hydro.read_raster(os.path.join(RD, "slope_30m_basin.tif"))
HS, _, _ = hydro.read_raster(os.path.join(RD, "hillshade_30m_basin.tif"))
DEM = np.where(DEM < -1000, np.nan, DEM)
HS = np.where(HS <= 0, np.nan, HS)

BMG, BGT, _ = hydro.read_raster(os.path.join(BASE, "raster", "basemap_manas.tif"))
BM = np.transpose(BMG, (1, 2, 0)).astype(np.uint8)
BME = (BGT[0], BGT[0] + BM.shape[1] * BGT[1], BGT[3] + BM.shape[0] * BGT[5], BGT[3])


def contour_lines(d, extent, interval=100.0, base=0.0):
    from osgeo import gdal as _g, ogr as _o, osr as _s
    d = np.nan_to_num(np.asarray(d, np.float32), nan=-9999.0)
    h, w = d.shape
    gt = (extent[0], (extent[1] - extent[0]) / w, 0.0,
          extent[3], 0.0, -(extent[3] - extent[2]) / h)
    tmp = os.path.join(BASE, "_tmp_c.tif")
    hydro.write_raster(tmp, d, gt, "", nodata=-9999)
    src = _g.Open(tmp)
    mem = _o.GetDriverByName("Memory").CreateDataSource("m")
    srs = _s.SpatialReference(); srs.ImportFromEPSG(32645)
    lyr = mem.CreateLayer("c", srs, _o.wkbLineString)
    lyr.CreateField(_o.FieldDefn("elev", _o.OFTReal))
    _g.ContourGenerate(src.GetRasterBand(1), interval, base, [], 1, -9999.0, lyr, -1, 0)
    out = []
    for f in lyr:
        g = f.GetGeometryRef()
        if g is None:
            continue
        n = g.GetGeometryCount()
        parts = [g.GetGeometryRef(i) for i in range(n)] if n else [g]
        for p in parts:
            if p is None or p.GetPointCount() < 2:
                continue
            out.append((np.array([p.GetX(k) for k in range(p.GetPointCount())]),
                        np.array([p.GetY(k) for k in range(p.GetPointCount())]),
                        float(f.GetField("elev"))))
    src = None; mem = None
    try:
        os.remove(tmp)
    except OSError:
        pass
    return out


def clip_lines(lines, poly):
    """把等高线裁到流域边界内"""
    from shapely.geometry import LineString, MultiLineString
    out = []
    for xs, ys, zz in lines:
        try:
            g = LineString(np.column_stack([xs, ys])).intersection(poly)
        except Exception:
            continue
        if g.is_empty:
            continue
        parts = g.geoms if isinstance(g, MultiLineString) else [g]
        for p in parts:
            if p.length <= 0:
                continue
            c = np.array(p.coords)
            out.append((c[:, 0], c[:, 1], zz))
    return out


def draw_contours(ax, d, e, interval=100, index=500, z=5, clip=None):
    lines = contour_lines(d, e, interval)
    if clip is not None:
        lines = clip_lines(lines, clip)
    minor = [l for l in lines if l[2] % index]
    major = [l for l in lines if l[2] % index == 0]
    if minor:
        ax.add_collection(LineCollection([np.column_stack(p[:2]) for p in minor],
                                         colors="#c8a24a", linewidths=0.35, alpha=0.9, zorder=z))
    if major:
        ax.add_collection(LineCollection([np.column_stack(p[:2]) for p in major],
                                         colors="#8a5a00", linewidths=0.9, zorder=z + 1))
    xl = ax.get_xlim(); yl = ax.get_ylim()
    mx = (xl[1] - xl[0]) * 0.03; my = (yl[1] - yl[0]) * 0.03
    placed = []
    for xs, ys, zz in major:
        if len(xs) < 8:
            continue
        dd = np.hypot(np.diff(xs), np.diff(ys)); s = np.concatenate([[0.], np.cumsum(dd)])
        total = s[-1]
        for k in range(max(1, int(total / 12000))):
            t = total * (k + .5) / max(1, int(total / 12000))
            i = int(np.searchsorted(s, t)); i = min(max(i, 3), len(xs) - 4)
            x, y = xs[i], ys[i]
            if not (xl[0] + mx < x < xl[1] - mx and yl[0] + my < y < yl[1] - my):
                continue
            if any((x - px) ** 2 + (y - py) ** 2 < 5e6 for px, py in placed):
                continue
            placed.append((x, y))
            ang = np.degrees(np.arctan2(ys[i + 3] - ys[i - 3], xs[i + 3] - xs[i - 3]))
            ang = ang - 180 if ang > 90 else (ang + 180 if ang < -90 else ang)
            ax.text(x, y, f"{zz:.0f}", fontsize=6, color="#4e2600", rotation=ang,
                    rotation_mode="anchor", ha="center", va="center", zorder=z + 2,
                    path_effects=[pe.withStroke(linewidth=2.0, foreground="white")])


def frame(fig, ax, title, out):
    ax.set_xlim(EXT[0], EXT[2]); ax.set_ylim(EXT[1], EXT[3])
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_linewidth(1.2)
    maps.scalebar(ax, EXT, 10)
    maps.north_arrow(ax, EXT)
    ax.set_title(title, fontsize=15, fontweight="bold", pad=10)
    fig.savefig(out, dpi=fig.dpi, facecolor="white")
    plt.close(fig)
    print("[图]", os.path.basename(out))


# ============================================================ 01 流域·子流域·流网
fig, ax, ow = maps.new_fig(EXT)
cmap = plt.get_cmap("tab20")
for k, (_, r) in enumerate(subs.iterrows()):
    gpd.GeoSeries([r.geometry]).plot(ax=ax, facecolor=cmap(k % 20), alpha=0.35,
                                     edgecolor="#333333", lw=0.8, zorder=2)
    p = r.geometry.representative_point()
    ax.text(p.x, p.y, f"S{r['sub_id']}\n{r['area_km2']:.0f} $km^2$", ha="center", va="center",
            fontsize=9, fontweight="bold", zorder=6,
            path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])
for o, lw, c in [(3, 0.6, "#4a90c2"), (4, 1.0, "#2171b5"), (5, 1.6, "#08519c"), (6, 2.4, "#00204d")]:
    s = riv[riv["strahler"] == o]
    if len(s):
        s.plot(ax=ax, color=c, lw=lw, zorder=4)
basin.plot(ax=ax, facecolor="none", edgecolor="#d50000", lw=2.0, zorder=5)
x, y = [p for p in pts.geometry if True][0].x, [p for p in pts.geometry][0].y
ax.plot(x, y, marker="*", ms=18, mfc="#ffd400", mec="k", mew=1.2, zorder=8)
leg = [Patch(facecolor="gray", alpha=0.35, edgecolor="#333", label=f"子流域（{len(subs)} 个）"),
       Line2D([0], [0], color="#d50000", lw=2, label="流域界线")]
for o, lw, c in [(3, 0.6, "#4a90c2"), (4, 1.0, "#2171b5"), (5, 1.6, "#08519c"), (6, 2.4, "#00204d")]:
    leg.append(Line2D([0], [0], color=c, lw=lw + 0.3, label=f"河网 {o} 级"))
ax.legend(handles=leg, loc="upper left", fontsize=9, framealpha=0.92, edgecolor="k")
frame(fig, ax, "玛纳斯河上游流域  流域—子流域—流网图",
      os.path.join(MDIR, "01_流域子流域流网图.png"))

# ============================================================ 02 地形图
fig, ax, ow = maps.new_fig(EXT)
ax.set_xlim(EXT[0], EXT[2]); ax.set_ylim(EXT[1], EXT[3])
he = (DGT[0], DGT[0] + HS.shape[1] * DGT[1], DGT[3] + HS.shape[0] * DGT[5], DGT[3])
ax.imshow(np.ma.masked_invalid(HS), extent=he, cmap="gray", vmin=0, vmax=255, zorder=0)
im = ax.imshow(np.ma.masked_invalid(DEM), extent=he, cmap="terrain", vmin=2000, vmax=5100,
               alpha=0.62, interpolation="bilinear", zorder=1)
d2 = DEM[::2, ::2]
e2 = (he[0], he[1], he[3], he[2])
draw_contours(ax, d2, e2, 100, 500, z=4, clip=basin.geometry.union_all())
basin.plot(ax=ax, facecolor="none", edgecolor="#b00000", lw=1.6, zorder=7)
riv[riv["strahler"] >= 4].plot(ax=ax, color="#0d47a1", lw=1.0, zorder=6)
ax.set_position([0.02, 0.02, 0.845, 0.90])
cax = fig.add_axes([0.885, 0.26, 0.020, 0.42])
cb = fig.colorbar(im, cax=cax); cb.set_label("高程 / m", fontsize=10)
cb.ax.tick_params(labelsize=8)
ax.legend(handles=[Line2D([0], [0], color="#c8a24a", lw=1, label="等高线 100 m"),
                   Line2D([0], [0], color="#8a5a00", lw=1.4, label="计曲线 500 m")],
          loc="upper left", fontsize=9, framealpha=0.92, edgecolor="k")
frame(fig, ax, "玛纳斯河上游流域  地形图（等高距 100 m）",
      os.path.join(MDIR, "02_地形图.png"))

# ============================================================ 03 卫星影像图
fig, ax, ow = maps.new_fig(EXT)
ax.imshow(BM, extent=(BME[0], BME[1], BME[2], BME[3]), interpolation="nearest",
          resample=False, zorder=0)
basin.plot(ax=ax, facecolor="none", edgecolor="#ff2d2d", lw=1.8, zorder=5)
frame(fig, ax, "玛纳斯河上游流域  卫星影像图", os.path.join(MDIR, "03_卫星影像图.png"))
print("完成")
