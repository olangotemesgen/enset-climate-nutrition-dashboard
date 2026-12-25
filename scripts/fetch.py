"""Download the open source data in parallel. Usage: python scripts/fetch.py [raw_dir]
Only the Ethiopia window of each climate raster is read, so this takes about a minute."""
import json, os, sys, zipfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np, rasterio
from rasterio.windows import from_bounds

RAW = sys.argv[1] if len(sys.argv) > 1 else "raw"
os.makedirs(RAW, exist_ok=True)
MODELS = ["ACCESS-CM2", "IPSL-CM6A-LR", "MIROC6", "MPI-ESM1-2-HR", "MRI-ESM2-0"]
SSPS, PERIODS = ["ssp245", "ssp585"], ["2021-2040", "2041-2060"]
BBOX = (32.5, 3, 48.5, 15.5)
GEO = "https://geodata.ucdavis.edu"
HDX = ("https://data.humdata.org/dataset/cb58fa1f-687d-4cac-81a7-655ab1efb2d0/resource/"
       "8fb9ee8c-d775-4ec5-8ee1-aa77b3f5b439/download/eth_admin_boundaries.geojson.zip")
DHS = ["CN_NUTS_C_HA2", "CN_NUTS_C_WH2", "CN_NUTS_C_WA2", "CN_IYCF_C_4FA", "AN_NUTS_W_THN", "AN_ANEM_W_ANY"]
ZEN = "https://zenodo.org/api/records/7949946/files/"
FILES = {"boundaries.zip": HDX,
         "gbif.json": "https://api.gbif.org/v1/occurrence/search?scientificName=Ensete%20ventricosum"
                      "&country=ET&hasCoordinate=true&limit=300",
         "inventory.csv": ZEN + "enset_landrace_inventory.csv/content",
         "traits.csv": ZEN + "enset_landrace_traits.csv/content",
         **{f"dhs_{i}.json": "https://api.dhsprogram.com/rest/dhs/data?countryIds=ET&indicatorIds="
            f"{i}&breakdown=all&perpage=1000&f=json" for i in DHS}}

def get(item):
    name, url = item
    path = f"{RAW}/{name}"
    if not os.path.exists(path):
        req = urllib.request.Request(url, headers={"User-Agent": "enset-dashboard-build"})
        with urllib.request.urlopen(req, timeout=90) as r, open(path + ".part", "wb") as f:
            f.write(r.read())
        os.replace(path + ".part", path)
    return name

def window(job):
    name, url, bands = job
    path = f"{RAW}/{name}.npz"
    if not os.path.exists(path):
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4",
                          GDAL_HTTP_TIMEOUT="60"), rasterio.open(url) as d:
            w = from_bounds(*BBOX, d.transform).round_offsets().round_lengths()
            a = d.read(bands, window=w, masked=True).astype("f4").filled(np.nan)
            np.savez_compressed(path, a=a, t=np.array(d.window_transform(w))[:6])
    return name

rasters = [(f"base_{n}", f"/vsizip//vsicurl/{GEO}/climate/worldclim/2_1/base/wc2.1_5m_{z}.zip/wc2.1_5m_{t}.tif", [1])
           for n, z, t in (("bio1", "bio", "bio_1"), ("bio12", "bio", "bio_12"), ("elev", "elev", "elev"))]
rasters += [(f"{m}_{s}_{p}", f"/vsicurl/{GEO}/cmip6/5m/{m}/{s}/wc2.1_5m_bioc_{m}_{s}_{p}.tif", [1, 12])
            for m in MODELS for s in SSPS for p in PERIODS]
if __name__ == "__main__":
    with ThreadPoolExecutor(5) as ex:
        for n in ex.map(get, FILES.items()): print("ok", n)
        for n in ex.map(window, rasters): print("ok", n)
