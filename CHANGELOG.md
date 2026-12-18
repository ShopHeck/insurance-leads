# Changelog

All notable changes to **MO Insurance Desk** are documented here.

## v1.0.0 — 2026-12-18

Initial standalone fork from `ShopHeck/solar-leads` (Permit Desk v25.4),
refactored into a single-agency Missouri insurance workbench for **St. Louis
County**, **Jefferson County**, and **St. Francois County** across Homeowners,
Business Auto, and Commercial lines.

### Added
- **Missouri County Classifier (`classifyMissouriCounty`):** Classifies cities,
  ZIP codes, and explicit county names into `St. Louis`, `Jefferson`,
  `St. Francois`, or `Other MO` (excluding St. Louis City and out-of-footprint
  MO metros from target queues), paired with a UI county chip bar.
- **Line-Specific Dedupe Keys (`leadKey`):** Isolated primary keys
  (`MO|HOME|<CITY>|<NORM_ADDR>`, `MO|DOT|<USDOT>`, `MO|BIZ|<NORM_ENTITY>`) so
  homeowners, fleets, and commercial entities at overlapping addresses never
  collide.
- **Data Ingestion Pipelines:**
  - `scripts/fmcsa_mo_pull.py` (stdlib Python) — pulls Missouri FMCSA carriers
    (live DOT Socrata or local CSV/JSON), filters to the 3 target counties,
    flags `fmcsa_pending_cancel`, `fmcsa_new_usdot`, and `fmcsa_renewal_window`,
    marks `skipTraceNeeded: false`, and outputs `data/mo_fmcsa_leads.json`.
  - `scripts/mo_sos_import.py` (stdlib Python) — filters MO Secretary of State
    new LLC/Corp filings to target counties and flags high-insurance-need trades.
  - Updated `scripts/market_scout.py` and `scripts/market_watch.py` for St.
    Louis, Jefferson, and St. Francois County roofing, residential, and
    commercial permits.
  - One-click browser importers for FMCSA JSON/CSV, County Recorder of Deeds
    CSV/JSON, MO SOS CSV/JSON, and Permit Contractor Harvester
    (`extractContractorsFromPermits`).
- **Insurance Scoring, X-Date & Queues:**
  - Trigger-urgency `scoreLead` (0–100, Tiers A/B/C), fleet (`power_units >= 3`)
    and property/project value multipliers, exact −5 `dncStale` penalty, and
    hard cap `< 50` for litigators/DNC rows.
  - Automatic `x_date` computation (from FMCSA renewal/cancel or +12 months from
    deed/permit/formation date), inline `x_date` and `disposition` editor in the
    Lead Inspector, and 5 agency queues (`hot_business_auto`, `hot_homeowners`,
    `hot_commercial`, `x_date_upcoming`, `multi_line_bundle`).
  - Rep-readable `evidenceLine` and 18-column `AGENT_CSV_COLS` export with
    consumer DNC/litigator/stale ship-gate and visible TCPA / FCC 26-67
    compliance banner.
- **Regression Suite (`tests/engine.test.cjs`):** 46 dependency-free Node
  assertions covering stripped solar symbols, MO county classification,
  multi-key dedupe, scoring, consumer ship-gates, FMCSA/deed/SOS/permit
  normalization, contractor harvesting, multi-line bundles, and CSV export.

### Removed
- Stripped solar-only files (`offer.html`, `scripts/accela_orphan_pull.mjs`,
  `data/accela_orphans.json`, `docs/audit-2026-08-15.md`) and all solar /
  multi-buyer resale engine and UI code (Google Solar, EIA/utility rates,
  battery-gap, defunct solar installers, Tampa/Accela orphan recovery, NYC
  PLUTO, buyer exclusivity locks, pack pricing, and buyer CRM).
