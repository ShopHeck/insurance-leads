# MO Insurance Desk · v1.0.0

Single-file, zero-build insurance lead-generation workbench for an independent
agency serving three Missouri counties:

- **Target Geography:** **St. Louis County**, **Jefferson County**, and **St. Francois County**, MO
- **Target Lines:**
  1. **Homeowners Insurance** (`homeowners`) — roofing/new-build/remodel permits + County Recorder of Deeds transfers
  2. **Business Auto Insurance** (`business_auto`) — FMCSA motor carriers & fleets (pending cancellations, new USDOTs, 45–90d renewals)
  3. **Commercial Insurance** (`commercial`) — GL, BOP, Commercial Property, and Contractors (MO SOS new trade filings, commercial buildouts, permit contractor harvester)

Forked from `ShopHeck/solar-leads` preserving its single-file HTML + IndexedDB +
stdlib Python + dependency-free Node test architecture, stripped of all solar
and multi-buyer resale machinery.

## Run it

Open `index.html` directly in Chrome or Safari (or serve locally with
`python3 -m http.server`). All state persists in the browser via IndexedDB
(`mo-insurance-desk`), with optional Cloud Sync in **Sources & settings**.

## Data Ingestion Workflows

### 1. Business Auto — FMCSA (Priority 1)

```bash
# Pull live MO carriers from DOT Socrata and filter to target 3 counties:
python3 scripts/fmcsa_mo_pull.py

# Or process a local FMCSA bulk/delta CSV or JSON export:
python3 scripts/fmcsa_mo_pull.py --input path/to/fmcsa_mo.csv --out data/mo_fmcsa_leads.json
```

Import `data/mo_fmcsa_leads.json` via **Sources & settings (☰) → Import FMCSA JSON/CSV**.
FMCSA rows include direct officer contact info (`skipTraceNeeded: false`) and
automatically bypass Tracerfy/Apify skip-tracing.

### 2. Homeowners — Permits + County Deeds

- Pull open municipal/county roofing & residential permits (or use **PermitStack** / **Shovels** configured for `MO` where open APIs are sparse in Jefferson & St. Francois counties).
- Scout open Missouri permit APIs with:
  ```bash
  python3 scripts/market_scout.py
  ```
- Import St. Louis, Jefferson, or St. Francois County Recorder of Deeds CSV/JSON exports via **Sources & settings (☰) → Import Deeds CSV/JSON**.

### 3. Commercial — Missouri SOS + Permit Contractor Harvester

```bash
python3 scripts/mo_sos_import.py --input path/to/mo_sos.csv --out data/mo_sos_leads.json
```

- Import `data/mo_sos_leads.json` (or drop a raw MO SOS CSV directly in the drawer).
- Click **Harvest contractors** (or pull permits) to automatically spin off deduplicated `commercial` contractor leads (`MO|BIZ|<ENTITY>`) with 12-month permit counts and Business Auto cross-sell flags.

## Dedupe Keys & Agent Queues

| Line | Dedupe Key | Queues |
| :--- | :--- | :--- |
| `homeowners` | `MO\|HOME\|<CITY>\|<NORM_ADDR>` | `hot_homeowners`, `x_date_upcoming`, `multi_line_bundle` |
| `business_auto` | `MO\|DOT\|<USDOT_NUMBER>` | `hot_business_auto`, `x_date_upcoming`, `multi_line_bundle` |
| `commercial` | `MO\|BIZ\|<NORM_ENTITY_NAME>` | `hot_commercial`, `x_date_upcoming`, `multi_line_bundle` |

Exports use a tight 18-column closer-facing schema (`AGENT_CSV_COLS`) including
`x_date`, `why_this_lead`, `dnc_status`, and `disposition`.

## Compliance Guardrails (TCPA & FCC 26-67)

- Consumer (`homeowners`) dial/SMS exports automatically suppress DNC-flagged,
  TCPA litigator, invalid, stale (`>31d` since RealValidito scrub), and
  tombstoned rows.
- Pre-2023 federal TCPA Prior Express Written Consent (PEWC) rules still govern
  autodialed/prerecorded marketing calls & texts.
- Honor all opt-outs within **10 business days** (FCC 26-67, effective Nov 25,
  2026) and immediately set `disposition = "dnc"` in the workbench (via Lead
  Inspector or **Import dispositions**) to permanently tombstone the row.

## Tests

```bash
node tests/engine.test.cjs
```

Dependency-free Node test runner extracting `<script id="engine">` directly
from `index.html`. Runs automatically via `.github/workflows/test.yml`.
