#!/usr/bin/env python3
"""生成整幅矩形卫星底图（不做裁剪掩膜），覆盖流域外接矩形 + 14 km。"""
import os, sys
import numpy as np
import geopandas as gpd
from osgeo import gdal, osr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro, maps

gdal.UseExceptions()
basin = gpd.read_file(os.path.join(hydro.OUT, "vector", "manas_hydro.gpkg"), layer="basin")
b = basin.total_bounds
PAD = 14000
EXT = (b[0] - PAD, b[1] - PAD, b[2] + PAD, b[3] + PAD)
OUT_W = 3400
DST = os.path.join(hydro.OUT, "raster", "basemap_manas.tif")

print("范围", [round(v) for v in EXT], f"宽 {(EXT[2]-EXT[0])/1000:.1f} km")
img, ext = maps.build_basemap(EXT, OUT_W, z=12)
h, w = img.shape[:2]
print("影像", img.shape, f"分辨率 {abs(EXT[2]-EXT[0])/w:.1f} m/px")

gt = (EXT[0], (EXT[2] - EXT[0]) / w, 0.0, EXT[3], 0.0, -(EXT[3] - EXT[1]) / h)
srs = osr.SpatialReference(); srs.ImportFromEPSG(hydro.EPSG)
ds = gdal.GetDriverByName("GTiff").Create(
    DST, w, h, 3, gdal.GDT_Byte,
    options=["TILED=YES", "COMPRESS=JPEG", "JPEG_QUALITY=88", "BIGTIFF=IF_SAFER"])
ds.SetGeoTransform(gt)
ds.SetProjection(srs.ExportToWkt())
for i in range(3):
    ds.GetRasterBand(i + 1).WriteArray(img[:, :, i])
ds.FlushCache(); ds = None
print("已写出", DST, f"{os.path.getsize(DST)/1e6:.1f} MB")
