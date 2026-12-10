#!/usr/bin/env python3
"""把栅格与等高线裁剪到流域边界内（流域外置 nodata）。"""
import os, sys
import numpy as np
from osgeo import gdal, ogr, osr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro, run_pipeline as rp

gdal.UseExceptions()
st = rp.load_state()
dem, W, down, acc2, gt, proj = rp.load_fine()
lab = np.load(os.path.join(hydro.WORK, "subbasin_lab.npy"))
mask = lab > 0
print("流域像元", int(mask.sum()), " 占比", round(float(mask.mean() * 100), 1), "%")

# 裁剪窗口：流域外接矩形 + 2 km
rr, cc = np.nonzero(mask)
M = 2000.0 / gt[1]
r0 = max(0, int(rr.min() - M)); r1 = min(mask.shape[0], int(rr.max() + M) + 1)
c0 = max(0, int(cc.min() - M)); c1 = min(mask.shape[1], int(cc.max() + M) + 1)
gt = (gt[0] + c0 * gt[1], gt[1], gt[2], gt[3] + r0 * gt[5], gt[4], gt[5])
mask = mask[r0:r1, c0:c1]
print("裁剪窗口", mask.shape, f"{(c1-c0)*gt[1]/1000:.0f} x {(r1-r0)*abs(gt[5])/1000:.0f} km")

RD = os.path.join(hydro.OUT, "raster")
BD = os.path.join(RD, "basin")
os.makedirs(BD, exist_ok=True)


def clip_raster(src, dst, dtype=gdal.GDT_Float32, nodata=None):
    a, g, p = hydro.read_raster(src)
    a = a[r0:r1, c0:c1]
    out = np.where(mask, a, nodata)
    hydro.write_raster(dst, out, gt, p, gdt=dtype, nodata=nodata)
    print("  ->", os.path.basename(dst), f"{os.path.getsize(dst)/1e6:.1f} MB")


clip_raster(os.path.join(RD, "dem_30m.tif"), os.path.join(BD, "dem_30m_basin.tif"),
            nodata=-9999.0)
clip_raster(os.path.join(RD, "slope_30m.tif"), os.path.join(BD, "slope_30m_basin.tif"),
            nodata=-9999.0)
clip_raster(os.path.join(RD, "hillshade_30m.tif"), os.path.join(BD, "hillshade_30m_basin.tif"),
            nodata=0.0)
a, g, p = hydro.read_raster(os.path.join(RD, "flowacc_30m.tif"))
a = a[r0:r1, c0:c1]
out = np.where(mask, a, -1).astype(np.int32)
hydro.write_raster(os.path.join(BD, "flowacc_30m_basin.tif"), out, gt, p,
                   gdt=gdal.GDT_Int32, nodata=-1)
print("  -> flowacc_30m_basin.tif")

# 等高线裁剪
src = os.path.join(hydro.OUT, "vector", "contours.gpkg")
dst = os.path.join(hydro.OUT, "vector", "contours_basin.gpkg")
cut = os.path.join(hydro.OUT, "vector", "shp", "basin.shp")
if os.path.exists(dst):
    os.remove(dst)
gdal.VectorTranslate(dst, src, options=gdal.VectorTranslateOptions(
    layers=["contours"], clipSrc=cut, format="GPKG"))
print("  -> contours_basin.gpkg", f"{os.path.getsize(dst)/1e6:.1f} MB")
ds = ogr.Open(dst)
lyr = ds.GetLayer(0)
print("  等高线要素数:", lyr.GetFeatureCount())
