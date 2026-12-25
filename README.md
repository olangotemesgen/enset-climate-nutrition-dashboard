# Enset, climate and nutrition in Ethiopia

**Dashboard:** https://olangotemesgen.github.io/enset-climate-nutrition-dashboard/

A prototype that brings together open data on climate projections, enset (*Ensete ventricosum*) landrace diversity and nutrition in Ethiopia. By Temesgen Magule Olango.

## Tables in `data/`

| File | One row per | Contents |
|---|---|---|
| `woreda_climate_enset.csv` | woreda (1,148) | Altitude, 1970–2000 climate, projected change (median of 5 models), number of models projecting more rain, open enset records |
| `woreda_climate_by_model.csv` | woreda, scenario, period and model | Warming (°C) and rainfall change (%) |
| `enset_diversity_by_kebele.csv` | surveyed kebele (20) | Farms, altitude, landraces |
| `enset_landraces.csv` | named landrace (296) | Farms, kebeles and farmer-reported traits (%) |
| `nutrition_dhs.csv` | indicator, survey and group | Published DHS estimates, 2000 to 2024–25 |

## Rebuild

```bash
pip install -r requirements.txt
python scripts/fetch.py   # downloads to raw/
python scripts/build.py   # writes data/ and docs/data/
python -m http.server -d docs
```

## Method

- Woreda climate values are area averages of WorldClim 2.1 data at 5 arc-minutes (about 9 km). Change is relative to 1970–2000.
- Models: ACCESS-CM2, IPSL-CM6A-LR, MIROC6, MPI-ESM1-2-HR and MRI-ESM2-0. Scenarios: SSP2-4.5 and SSP5-8.5. Periods: 2021–2040 and 2041–2060.
- Enset records are published only as counts per woreda, not as coordinates.
- The landrace file holds 374 distinct household IDs; its description says 375.

## Limits

The maps show climate change, not enset suitability. Open enset records are few and unevenly collected. Landrace traits are farmers' reports, and names may not match genotypes. Regional nutrition values should not be read as woreda values.

## Sources and terms

Each source keeps its own terms.

- **Climate:** [WorldClim 2.1](https://www.worldclim.org) (Fick and Hijmans, 2017) and CMIP6. Free for academic and other non-commercial use. The original rasters are not redistributed here.
- **Landraces:** Blomme et al. (2023), [doi:10.5281/zenodo.7949946](https://doi.org/10.5281/zenodo.7949946), CC BY 4.0.
- **Enset records:** [GBIF](https://www.gbif.org), retrieved December 2026. Records are CC0, CC BY or CC BY-NC.
- **Nutrition:** [The DHS Program API](https://api.dhsprogram.com), ICF.
- **Boundaries:** [UN OCHA](https://data.humdata.org/dataset/cod-ab-eth), CC BY-IGO. They do not imply any position on contested areas.
