# Missouri Target Market Data Coverage

Target footprint for **MO Insurance Desk**:

1. **St. Louis County, MO** — Clayton, Kirkwood, Webster Groves, Chesterfield, Florissant, Ballwin, Manchester, Maryland Heights, Creve Coeur, Mehlville, Oakville, Sunset Hills, Fenton, Affton, Hazelwood, Bridgeton, University City, Wildwood, Eureka, Valley Park.
2. **Jefferson County, MO** — Arnold, Festus, Crystal City, Hillsboro, De Soto, Herculaneum, Pevely, Imperial, Barnhart, High Ridge, House Springs, Cedar Hill, Byrnes Mill, Dittmer, Kimmswick.
3. **St. Francois County, MO** — Farmington, Park Hills, Bonne Terre, Desloge, Leadington, Leadwood, Bismarck, Knob Lick, Doe Run, French Village.

## Recommended Ingestion Mix by County

| County | Business Auto (FMCSA) | Homeowners | Commercial |
| :--- | :--- | :--- | :--- |
| **St. Louis County** | `scripts/fmcsa_mo_pull.py` (highest immediate ROI) | St. Louis County ArcGIS permits + PermitStack/Shovels (`MO`) + Recorder of Deeds CSV | MO SOS filings (`scripts/mo_sos_import.py`) + Permit Contractor Harvester |
| **Jefferson County** | `scripts/fmcsa_mo_pull.py` | PermitStack/Shovels (`MO` / county ZIPs) + Jefferson County Recorder of Deeds CSV | MO SOS filings + Permit Contractor Harvester |
| **St. Francois County** | `scripts/fmcsa_mo_pull.py` | PermitStack/Shovels (`MO` / `636xx` ZIPs) + St. Francois County Recorder of Deeds CSV | MO SOS filings + Permit Contractor Harvester |

Run `python3 scripts/market_scout.py` anytime to re-probe Socrata and ArcGIS Hub for newly published municipal permit portals across these three counties.
