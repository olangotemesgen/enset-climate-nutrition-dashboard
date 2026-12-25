"""Turn the raw downloads into tidy CSVs (data/) and dashboard JSON (docs/data/).
Usage: python scripts/build.py [raw_dir]"""
import json, sys, zipfile
import numpy as np, pandas as pd, shapely
from rasterio.features import rasterize
from rasterio.transform import Affine
from shapely.geometry import shape, Point
from fetch import MODELS, SSPS, PERIODS, DHS

RAW = sys.argv[1] if len(sys.argv) > 1 else "raw"
def dump(o, name): json.dump(o, open(f"docs/data/{name}", "w"), separators=(",", ":"), ensure_ascii=False)

# ---- woredas ----
z = zipfile.ZipFile(f"{RAW}/boundaries.zip")
feats = json.loads(z.read("eth_admin3.geojson"))["features"]
geoms = np.array([shapely.make_valid(shape(f["geometry"])) for f in feats])
w = pd.DataFrame([{"pcode": p["adm3_pcode"], "woreda": p["adm3_name"], "zone": p["adm2_name"],
                   "region": p["adm1_name"], "area_km2": round(p["area_sqkm"], 1)}
                  for p in (f["properties"] for f in feats)])

# ---- climate: area average per woreda, on a grid 5x finer than the 5-arc-minute source ----
K = 5
def load(n):
    d = np.load(f"{RAW}/{n}.npz"); return d["a"], Affine(*d["t"])
base, T = load("base_bio1")
Tf = T * Affine.scale(1 / K)
H, W = base.shape[1] * K, base.shape[2] * K
ids = rasterize([(g, i + 1) for i, g in enumerate(geoms)], (H, W), transform=Tf, fill=0, dtype="int32")
reps = [g.representative_point() for g in geoms]
def zonal(a):
    f = np.kron(a, np.ones((K, K), "f4")); ok = (ids > 0) & np.isfinite(f)
    n = np.bincount(ids[ok], minlength=len(w) + 1)[1:]
    s = np.bincount(ids[ok], weights=f[ok], minlength=len(w) + 1)[1:]
    out = np.divide(s, n, out=np.full(len(w), np.nan), where=n > 0)
    for i in np.where(n == 0)[0]:          # very small urban woredas
        c, r = ~T * (reps[i].x, reps[i].y); out[i] = a[int(r), int(c)]
    return out
w["altitude_m"] = zonal(load("base_elev")[0][0]).round(0)
t0, p0 = zonal(base[0]), zonal(load("base_bio12")[0][0])
w["temp_c_1970_2000"], w["rain_mm_1970_2000"] = t0.round(2), p0.round(0)
rows, cube = [], {}
for s in SSPS:
    for p in PERIODS:
        dT, dP = [], []
        for m in MODELS:
            a, t = load(f"{m}_{s}_{p}"); assert t == T
            dT.append(zonal(a[0]) - t0); dP.append((zonal(a[1]) / p0 - 1) * 100)
        dT, dP = np.array(dT), np.array(dP); cube[s, p] = (dT, dP)
        wet = (dP > 0).sum(0)
        for i, pc in enumerate(w.pcode):
            for j, m in enumerate(MODELS):
                rows.append((pc, s, p, m, round(dT[j, i], 2), round(dP[j, i], 1)))
        tag = f"{s}_{p.replace('-', '_')}"
        w[f"warming_c_{tag}"] = np.median(dT, 0).round(2)
        w[f"rain_change_pct_{tag}"] = np.median(dP, 0).round(1)
        w[f"models_wetter_{tag}"] = wet

# ---- enset records and survey sites, published as woreda counts only ----
g = json.load(open(f"{RAW}/gbif.json")); assert g["endOfRecords"]
tree = shapely.STRtree(geoms); cnt = np.zeros(len(w), int); outside = 0
for r in g["results"]:
    hit = tree.query(Point(r["decimalLongitude"], r["decimalLatitude"]), predicate="intersects")
    if len(hit): cnt[hit[0]] += 1
    else: outside += 1
w["gbif_enset_records"] = cnt
w.to_csv("data/woreda_climate_enset.csv", index=False)
pd.DataFrame(rows, columns=["pcode", "scenario", "period", "model", "warming_c", "rain_change_pct"]
             ).to_csv("data/woreda_climate_by_model.csv", index=False)

simp = shapely.coverage_simplify(geoms, 0.012)
def rings(gm):
    polys = [q for q in shapely.get_parts(gm) if q.geom_type == "Polygon"]
    return [[[round(x, 2), round(y, 2)] for x, y in r.coords] for q in polys for r in [q.exterior, *q.interiors]]
r1 = json.loads(z.read("eth_admin1.geojson"))["features"]
g1 = shapely.coverage_simplify(np.array([shapely.make_valid(shape(f["geometry"])) for f in r1]), 0.012)
dump({"models": MODELS, "regions": [rings(x) for x in g1],
      "w": [{"n": a.woreda, "z": a.zone, "r": a.region, "alt": a.altitude_m, "t": a.temp_c_1970_2000,
             "p": a.rain_mm_1970_2000, "g": int(a.gbif_enset_records), "s": rings(simp[i]),
             "d": {f"{s}|{p}": [cube[s, p][0][:, i].round(2).tolist(), cube[s, p][1][:, i].round(1).tolist()]
                   for s in SSPS for p in PERIODS}} for i, a in enumerate(w.itertuples())]}, "climate.json")

# ---- landrace diversity (Blomme et al. 2023) ----
inv = pd.read_csv(f"{RAW}/inventory.csv"); tr = pd.read_csv(f"{RAW}/traits.csv")
hh = inv.groupby(["zone", "woreda", "kebele", "household_id"]).enset_landrace.nunique().rename("n").reset_index()
site = inv.groupby(["zone", "woreda", "kebele"]).agg(households=("household_id", "nunique"),
        median_altitude_m=("altitude", "median"), landraces=("enset_landrace", "nunique")).reset_index()
site = site.merge(hh.groupby("kebele").n.mean().round(1).rename("mean_landraces_per_farm").reset_index())
site.to_csv("data/enset_diversity_by_kebele.csv", index=False)
farms = inv.groupby("enset_landrace").agg(farms=("household_id", "nunique"), kebeles=("kebele", "nunique")).reset_index()
lr = farms.merge(tr, how="left"); lr.sort_values("farms", ascending=False).to_csv("data/enset_landraces.csv", index=False)
top = lr[lr.nr_reported >= 10]
TR = ["suited_drought_perc", "suited_poorsoil_perc", "suited_frost_perc", "disease_tolerant_perc", "use_amicho_perc", "use_medicinal_perc"]
dump({"households": len(hh), "landraces": int(inv.enset_landrace.nunique()),
      "single_farm": int((farms.farms == 1).sum()), "sites": site.to_dict("records"),
      "top": top[["enset_landrace", "nr_reported", "farms", *TR]].to_dict("records")}, "diversity.json")

# ---- nutrition (DHS Program) ----
KEEP = {"Total", "Region", "Residence", "Wealth quintile"}
d = pd.DataFrame([{"indicator_id": x["IndicatorId"], "indicator": x["Indicator"], "survey": x["SurveyId"],
                   "year": x["SurveyYear"], "group": x["CharacteristicCategory"], "category": x["CharacteristicLabel"].lstrip("."),
                   "value_pct": x["Value"], "n_unweighted": x["DenominatorUnweighted"], "preferred": x["IsPreferred"]}
                  for i in DHS for x in json.load(open(f"{RAW}/dhs_{i}.json"))["Data"] if x["CharacteristicCategory"] in KEEP])
d = d[d.preferred == 1].drop(columns="preferred").drop_duplicates(["indicator_id", "survey", "group", "category"])
d.to_csv("data/nutrition_dhs.csv", index=False)
dump(d.drop(columns=["indicator"]).to_dict("records"), "nutrition.json")
dump({"woredas": len(w), "gbif": len(g["results"]), "gbif_outside": outside, "gbif_woredas": int((cnt > 0).sum())}, "summary.json")
print(open("docs/data/summary.json").read()); print(w.isna().sum()[lambda s: s > 0])
print(w.filter(regex="warming|rain_change|models").describe().T[["min", "50%", "max"]])
print(d.groupby(["indicator_id", "year"]).size())
