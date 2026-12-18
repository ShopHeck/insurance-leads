#!/usr/bin/env node
// Engine regression tests for MO Insurance Desk (index.html).
// Dependency-free: extracts <script id="engine"> from index.html and exercises
// all Missouri insurance logic. Run: node tests/engine.test.cjs
const fs = require("fs");
const path = require("path");

const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
const m = html.match(/<script id="engine">([\s\S]*?)<\/script>/);
if (!m) { console.error("engine script block not found in index.html"); process.exit(1); }
const mod = { exports: {} };
new Function("module", m[1])(mod);
const E = mod.exports;

let pass = 0, fail = 0;
const t = (name, cond) => { cond ? pass++ : (fail++, console.log("FAIL — " + name)); };

const TODAY = "2026-12-18";

// --- 1. Stripped solar / multi-buyer symbols must be absent ---
const strippedSymbols = [
  "googleSolarLookup", "roofQualify", "UTILITY_RATES", "METRO_RATES", "utilityRateFor",
  "solarEconomics", "batteryGap", "solarReady", "matchDefunct", "installerStatus",
  "defunctBrandQueries", "isTampaBayCity", "isTampaBayLead", "orphanRecoveryGeo",
  "orphanRecoveryPlan", "ACCELA_ORPHAN_PORTALS", "parseAccelaAddress", "normalizeAccelaOrphan",
  "metroLocksBlocking", "PACK_PRICE_DEFAULTS", "BUYER_PACKS", "buyerProspects",
];
t("all solar & multi-buyer symbols stripped from ENGINE",
  strippedSymbols.every(sym => E[sym] === undefined));

// --- 2. Missouri county classification (St. Louis, Jefferson, St. Francois + Other MO) ---
t("St. Louis County by city (Clayton, Kirkwood, Chesterfield, Florissant, Ballwin, Fenton)",
  E.classifyMissouriCounty({ city: "Clayton" }) === "St. Louis" &&
  E.classifyMissouriCounty({ city: "Kirkwood" }) === "St. Louis" &&
  E.classifyMissouriCounty({ city: "Chesterfield" }) === "St. Louis" &&
  E.classifyMissouriCounty({ city: "Florissant" }) === "St. Louis" &&
  E.classifyMissouriCounty({ city: "Ballwin" }) === "St. Louis" &&
  E.classifyMissouriCounty({ city: "Fenton" }) === "St. Louis");
t("St. Louis County by ZIP (63105, 63017, 63122, 63129, 63026)",
  E.classifyMissouriCounty({ zip: "63105" }) === "St. Louis" &&
  E.classifyMissouriCounty({ zip: "63017" }) === "St. Louis" &&
  E.classifyMissouriCounty({ zip: "63122" }) === "St. Louis" &&
  E.classifyMissouriCounty({ zip: "63129" }) === "St. Louis" &&
  E.classifyMissouriCounty({ zip: "63026" }) === "St. Louis");
t("Jefferson County by city & ZIP (Arnold, Festus, Hillsboro, De Soto, Imperial, 63010, 63028, 63050)",
  E.classifyMissouriCounty({ city: "Arnold" }) === "Jefferson" &&
  E.classifyMissouriCounty({ city: "Festus" }) === "Jefferson" &&
  E.classifyMissouriCounty({ city: "Hillsboro" }) === "Jefferson" &&
  E.classifyMissouriCounty({ city: "De Soto" }) === "Jefferson" &&
  E.classifyMissouriCounty({ city: "Imperial" }) === "Jefferson" &&
  E.classifyMissouriCounty({ zip: "63010" }) === "Jefferson" &&
  E.classifyMissouriCounty({ zip: "63028" }) === "Jefferson" &&
  E.classifyMissouriCounty({ zip: "63050" }) === "Jefferson");
t("St. Francois County by city & ZIP (Farmington, Park Hills, Bonne Terre, Desloge, 63640, 63601, 63628)",
  E.classifyMissouriCounty({ city: "Farmington" }) === "St. Francois" &&
  E.classifyMissouriCounty({ city: "Park Hills" }) === "St. Francois" &&
  E.classifyMissouriCounty({ city: "Bonne Terre" }) === "St. Francois" &&
  E.classifyMissouriCounty({ city: "Desloge" }) === "St. Francois" &&
  E.classifyMissouriCounty({ zip: "63640" }) === "St. Francois" &&
  E.classifyMissouriCounty({ zip: "63601" }) === "St. Francois" &&
  E.classifyMissouriCounty({ zip: "63628" }) === "St. Francois");
t("Explicit county names resolve properly (incl. Saint Francois & St. Louis City exclusion)",
  E.classifyMissouriCounty({ county: "Saint Francois County" }) === "St. Francois" &&
  E.classifyMissouriCounty({ county: "Jefferson County" }) === "Jefferson" &&
  E.classifyMissouriCounty({ county: "St. Louis County" }) === "St. Louis" &&
  E.classifyMissouriCounty({ county: "St. Louis City" }) === "Other MO");
t("Non-target MO geos map to Other MO and fail target filter",
  E.classifyMissouriCounty({ city: "Kansas City", zip: "64101" }) === "Other MO" &&
  E.classifyMissouriCounty({ city: "Springfield", zip: "65801" }) === "Other MO" &&
  E.classifyMissouriCounty({ city: "St. Charles", zip: "63301" }) === "Other MO" &&
  E.classifyMissouriCounty({ city: "St. Louis", zip: "63101" }) === "Other MO" &&
  E.isTargetMissouriCounty({ city: "Kansas City", zip: "64101" }) === false &&
  E.isTargetMissouriCounty({ city: "Farmington", zip: "63640" }) === true);

// --- 3. Multi-key dedupe isolation ---
const homeKey1 = E.leadKey({ line: "homeowners", state: "MO", city: "Kirkwood", address: "123 Oak St. Apt 4" });
const homeKey2 = E.leadKey({ line: "homeowners", state: "MO", city: "Kirkwood", address: "123 OAK ST UNIT 4" });
const dotKey = E.leadKey({ line: "business_auto", state: "MO", usdot: "4123456", city: "Kirkwood", address: "123 Oak St" });
const bizKey = E.leadKey({ line: "commercial", state: "MO", business_name: "Ozark Roofing & Exteriors, LLC", city: "Kirkwood", address: "123 Oak St" });
t("homeowners key normalizes APT/UNIT identically", homeKey1 === "MO|HOME|KIRKWOOD|123 OAK ST # 4" && homeKey1 === homeKey2);
t("business_auto key uses MO|DOT|<USDOT>", dotKey === "MO|DOT|4123456");
t("commercial key uses MO|BIZ|<NORM_ENTITY>", bizKey === "MO|BIZ|OZARK ROOFING EXTERIORS LLC");
t("all three lines at the same street address produce distinct keys",
  new Set([homeKey1, dotKey, bizKey]).size === 3);

// --- 4. Insurance scoreLead bounds, multipliers, dncStale -5, litigator hard cap ---
const cleanAuto = {
  line: "business_auto", trigger_type: "fmcsa_pending_cancel", trigger_date: TODAY,
  power_units: 4, phoneStatus: "found", phone: "6365550101", dncScrub: "clean", phoneDnc: false,
  email: "ops@midwestfreight.com", x_date: "2027-01-05",
};
const sAuto = E.scoreLead(cleanAuto, { today: TODAY });
t("score within 0..100 and hot FMCSA cancel hits Tier A",
  sAuto.score >= 75 && sAuto.score <= 100 && sAuto.tier === "A");

const homeClean = {
  line: "homeowners", trigger_type: "new_roof_permit", trigger_date: "2026-12-01",
  estimated_value: 420000, occupancy: "owner_occupied", verified: "match",
  phoneStatus: "found", phone: "3145550199", dncScrub: "clean", phoneDnc: false, email: "home@example.com",
};
const sHomeFresh = E.scoreLead(homeClean, { today: TODAY });
const sHomeStale = E.scoreLead(homeClean, { today: TODAY, dncStale: true });
t("dncStale flag costs exactly 5 points", sHomeFresh.score - sHomeStale.score === 5);

const homeSmall = {
  line: "homeowners", trigger_type: "new_roof_permit", trigger_date: "2026-12-01",
  estimated_value: 200000, phoneStatus: "found", phone: "3145550188", dncScrub: "clean", phoneDnc: false,
};
const homeHighVal = { ...homeSmall, estimated_value: 380000 };
t("homeowners >= $350k adds +10 points",
  E.scoreLead(homeHighVal, { today: TODAY }).score - E.scoreLead(homeSmall, { today: TODAY }).score === 10);

const fleetSmall = {
  line: "business_auto", trigger_type: "fmcsa_renewal_window", trigger_date: "2027-02-01",
  power_units: 1, phoneStatus: "found", phone: "6365550122", dncScrub: "clean", phoneDnc: false,
};
const fleetLarge = { ...fleetSmall, power_units: 5 };
t("business_auto >= 3 power_units adds +10 points",
  E.scoreLead(fleetLarge, { today: TODAY }).score - E.scoreLead(fleetSmall, { today: TODAY }).score === 10);

const litLead = { ...cleanAuto, dncScrub: "litigator", phoneDnc: true };
const dncLead = { ...cleanAuto, dncScrub: "dnc", phoneDnc: true };
t("litigator hard-capped below Tier B (score <= 49, Tier C)",
  E.scoreLead(litLead, { today: TODAY }).score <= 49 && E.scoreLead(litLead, { today: TODAY }).tier === "C");
t("phoneDnc=true hard-capped below Tier B (score <= 49, Tier C)",
  E.scoreLead(dncLead, { today: TODAY }).score <= 49 && E.scoreLead(dncLead, { today: TODAY }).tier === "C");

// --- 5. Consumer DNC/litigator ship-gate enforcement ---
t("consumerDialSafe passes fresh DNC-clean homeowner", E.isConsumerDialSafe(homeClean) === true);
t("consumerDialSafe blocks litigator", E.isConsumerDialSafe({ ...homeClean, dncScrub: "litigator" }) === false);
t("consumerDialSafe blocks phoneDnc=true", E.isConsumerDialSafe({ ...homeClean, phoneDnc: true }) === false);
t("consumerDialSafe blocks invalid phone", E.isConsumerDialSafe({ ...homeClean, dncScrub: "invalid" }) === false);
t("consumerDialSafe blocks stale DNC (>31d)", E.isConsumerDialSafe({ ...homeClean, _dncStale: true }) === false);
t("consumerDialSafe blocks disposition=dnc", E.isConsumerDialSafe({ ...homeClean, disposition: "dnc" }) === false);
t("consumerDialSafe blocks tombstoned row", E.isConsumerDialSafe({ ...homeClean, _tombstoned: { reason: "opt-out" } }) === false);

const hotHomeQ = E.AGENT_QUEUES.find(q => q.id === "hot_homeowners");
t("hot_homeowners queue keeps owner_occupied DNC-clean fresh target-county lead",
  hotHomeQ.test({ ...homeClean, county: "St. Louis", _dncStale: false }, { today: TODAY }) === true);
t("hot_homeowners queue excludes stale DNC, absentee, litigator, and Other MO",
  hotHomeQ.test({ ...homeClean, county: "St. Louis", _dncStale: true }, { today: TODAY }) === false &&
  hotHomeQ.test({ ...homeClean, county: "St. Louis", occupancy: "absentee" }, { today: TODAY }) === false &&
  hotHomeQ.test({ ...homeClean, county: "St. Louis", dncScrub: "litigator" }, { today: TODAY }) === false &&
  hotHomeQ.test({ ...homeClean, county: "Other MO" }, { today: TODAY }) === false);

// --- 6. FMCSA trigger parsing & X-Date windowing ---
const fmCancel = E.normalizeFmcsaRow({
  dot_number: "4123456", legal_name: "JEFFCO HAULING LLC", company_officer_1: "Ray Miller",
  phone: "636-555-0190", email_address: "ray@jeffcohauling.com",
  phy_street: "500 Main St", phy_city: "Arnold", phy_state: "MO", phy_zip: "63010",
  power_units: "4", total_drivers: "5", pending_cancel_date: "2027-01-05",
}, TODAY);
t("FMCSA pending cancel triggers within 30d and skips Tracerfy",
  fmCancel.trigger_type === "fmcsa_pending_cancel" &&
  fmCancel.county === "Jefferson" &&
  fmCancel.lead_key === "MO|DOT|4123456" &&
  fmCancel.skipTraceNeeded === false &&
  fmCancel.phoneStatus === "found" &&
  fmCancel.x_date === "2027-01-05");

const fmNewDot = E.normalizeFmcsaRow({
  dot_number: "4999001", legal_name: "MINERAL AREA LOGISTICS LLC", officer_1: "Sam Cole",
  phone: "573-555-0144", phy_street: "120 Maple", phy_city: "Farmington", phy_state: "MO", phy_zip: "63640",
  power_units: "2", total_drivers: "2", add_date: "2026-12-01",
}, TODAY);
t("FMCSA new USDOT triggers within 45d and sets x_date +12m",
  fmNewDot.trigger_type === "fmcsa_new_usdot" &&
  fmNewDot.county === "St. Francois" &&
  fmNewDot.x_date === "2027-12-01");

const fmRenewal = E.normalizeFmcsaRow({
  dot_number: "3888111", legal_name: "WEST COUNTY EXCAVATING INC", officer_1: "Dan Price",
  phone: "314-555-0177", phy_street: "100 Clarkson Rd", phy_city: "Chesterfield", phy_state: "MO", phy_zip: "63017",
  power_units: "6", total_drivers: "8", renewal_date: "2027-02-04", add_date: "2022-02-04",
}, TODAY);
t("FMCSA renewal window triggers within 45-90d and populates x_date",
  fmRenewal.trigger_type === "fmcsa_renewal_window" &&
  fmRenewal.county === "St. Louis" &&
  fmRenewal.x_date === "2027-02-04" &&
  E.isXDateUpcoming(fmRenewal, 60, TODAY) === true);

const xQueue = E.AGENT_QUEUES.find(q => q.id === "x_date_upcoming");
t("x_date_upcoming queue includes 48d renewal and excludes >60d x_date",
  xQueue.test(fmRenewal, { today: TODAY }) === true &&
  xQueue.test(fmNewDot, { today: TODAY }) === false);

// --- 7. Permit normalization, contractor harvester, commercial routing, deeds, MO SOS, roofProfile ---
E.setVertical("roofing");
const resPermit = E.normalize(E.BUILTIN_SOURCES.st_louis_county_mo, "st_louis_county_mo", {
  PERMIT_NO: "P-2026-884", ISSUE_DATE: "2026-11-12", SITE_ADDR: "412 S Kirkwood Rd",
  CITY: "Kirkwood", ZIP: "63122", WORK_DESC: "TEAR OFF AND REROOF RESIDENTIAL DWELLING",
  CONTRACTOR: "GATEWAY ROOFING LLC", OWNER_NAME: "Jane Doe", PERMIT_CLASS: "RESIDENTIAL", EST_COST: "22500",
}, TODAY);
t("residential reroof permit normalizes to homeowners + new_roof_permit + St. Louis County",
  resPermit.line === "homeowners" && resPermit.trigger_type === "new_roof_permit" &&
  resPermit.county === "St. Louis" && resPermit.roof_window === "new" &&
  resPermit.x_date === "2027-11-12");

const comPermit = E.normalize(E.BUILTIN_SOURCES.st_louis_county_mo, "st_louis_county_mo", {
  PERMIT_NO: "C-2026-310", ISSUE_DATE: "2026-11-20", SITE_ADDR: "1000 Manchester Rd",
  CITY: "Manchester", ZIP: "63011", WORK_DESC: "COMMERCIAL TENANT FINISH RETAIL SUITE",
  CONTRACTOR: "GATEWAY ROOFING LLC", OWNER_NAME: "MANCHESTER RETAIL HOLDINGS LLC", PERMIT_CLASS: "COMMERCIAL", EST_COST: "185000",
}, TODAY);
t("commercial permit routes directly into commercial line with commercial_buildout trigger",
  comPermit.line === "commercial" && comPermit.trigger_type === "commercial_buildout" &&
  comPermit.county === "St. Louis" && comPermit.lead_key.startsWith("MO|BIZ|"));

const contractors = E.extractContractorsFromPermits([
  resPermit,
  comPermit,
  { ...resPermit, permit_id: "P-2026-901", issued_date: "2026-12-02", contractor: "GATEWAY ROOFING LLC" },
  { ...resPermit, permit_id: "P-2026-902", contractor: "OWNER BUILDER" },
], TODAY);
t("extractContractorsFromPermits deduplicates contractors, counts 12m permits, skips owner-builder",
  contractors.length === 1 &&
  contractors[0].lead_key === "MO|BIZ|GATEWAY ROOFING LLC" &&
  contractors[0].permit_count === 3 &&
  contractors[0].trigger_type === "active_permit_contractor" &&
  contractors[0].line === "commercial" &&
  contractors[0].cross_sell_lines.includes("business_auto"));

t("roofProfile marks <=12m reroof as new (discount) and 15+ yr roof as replacement (underwriting risk)",
  E.roofProfile({ reroof: "2026-06-01" }, null, TODAY).roofWindow === "new" &&
  E.roofProfile({ reroof: "2026-06-01" }, null, TODAY).roofTrigger === "new_roof_discount" &&
  E.roofProfile({ reroof: "2008-06-01" }, null, TODAY).roofWindow === "replacement" &&
  E.roofProfile({ reroof: "2008-06-01" }, null, TODAY).roofTrigger === "underwriting_risk");

const deedLead = E.normalizeDeedRow({
  grantee: "Robert & Maria Evans", property_address: "215 Hillcrest Dr",
  city: "Festus", zip: "63028", recording_date: "2026-12-05", sale_amount: "$385,000",
});
t("deed importer normalizes Jefferson County homeowner + x_date +12m",
  deedLead.line === "homeowners" && deedLead.county === "Jefferson" &&
  deedLead.trigger_type === "deed_transfer" && deedLead.estimated_value === 385000 &&
  deedLead.x_date === "2027-12-05");

const sosLead = E.normalizeMoSosRow({
  entity_name: "OZARK EXCAVATING & HAULING LLC", entity_type: "LLC",
  formation_date: "2026-12-01", charter_no: "LC01498821",
  registered_agent: "Ray Miller", city: "Farmington", zip: "63640",
});
t("MO SOS importer flags high-need trade in St. Francois County",
  sosLead.line === "commercial" && sosLead.county === "St. Francois" &&
  sosLead.trigger_type === "new_mo_llc_trades" && sosLead.lead_key === "MO|BIZ|OZARK EXCAVATING HAULING LLC");

// Multi-line bundle match across Commercial/Auto + Homeowners
const bundleHome = { ...deedLead, contact_name: "Ray Miller", phone: "636-555-0190", phoneStatus: "found", dncScrub: "clean", phoneDnc: false };
E.tagBundleMatches([fmCancel, bundleHome]);
const bundleQ = E.AGENT_QUEUES.find(q => q.id === "multi_line_bundle");
t("multi_line_bundle detects owner matched across Business Auto and Homeowners",
  fmCancel._bundleMatch === true && bundleHome._bundleMatch === true &&
  bundleQ.test(fmCancel, { today: TODAY }) === true &&
  bundleQ.test(bundleHome, { today: TODAY }) === true);

// --- 8. Rep-readable evidenceLine & AGENT_CSV_COLS schema ---
const evHome = E.evidenceLine({ ...resPermit, verified: "match" }, { today: TODAY });
const evAuto = E.evidenceLine(fmRenewal, { today: TODAY });
const evCom = E.evidenceLine({ ...sosLead, permit_count: 3, trade_category: "roofing" }, { today: TODAY });
t("evidenceLine formats Homeowners pitch cleanly",
  /Reroof permit P-2026-884/.test(evHome) && /St\. Louis Co/.test(evHome) && /new roof discount/.test(evHome) && /Census-verified/.test(evHome));
t("evidenceLine formats Business Auto pitch cleanly",
  /USDOT 3888111/.test(evAuto) && /6 units \/ 8 drivers/.test(evAuto) && /St\. Louis Co/.test(evAuto) && /renewal in 48d/.test(evAuto) && /direct FMCSA contact/.test(evAuto));
t("evidenceLine formats Commercial pitch cleanly",
  /New MO LLC \(2026-12-01\)/.test(evCom) && /St\. Francois Co/.test(evCom) && /3 local permits/.test(evCom) && /GL \+ Auto cross-sell/.test(evCom));

const expectedCols = [
  "lead_key", "line", "tier", "score", "county",
  "business_name", "contact_name", "phone", "email", "dnc_status",
  "address", "city", "state", "zip",
  "trigger_type", "x_date", "why_this_lead", "disposition",
];
const forbiddenCols = ["source", "sold_to", "enrich_cost", "lat", "lon", "description", "matched_address", "system_kw", "utility", "orphaned_brand"];
t("AGENT_CSV_COLS matches exact 18 closer-facing columns with zero operator junk",
  E.AGENT_CSV_COLS.length === 18 &&
  expectedCols.every((c, i) => E.AGENT_CSV_COLS[i] === c) &&
  forbiddenCols.every(c => !E.AGENT_CSV_COLS.includes(c)));

const expRow = E.agentExportRow({ ...resPermit, verified: "match", matched_address: "412 S KIRKWOOD RD, KIRKWOOD, MO, 63122", phone: "+13145550199", phoneStatus: "found", dncScrub: "clean", phoneDnc: false }, { today: TODAY });
t("agentExportRow populates Census address, x_date, why_this_lead, and clean dnc_status",
  expRow.address.startsWith("412 S KIRKWOOD RD") &&
  expRow.x_date === "2027-11-12" &&
  expRow.dnc_status === "clean" &&
  /Reroof permit P-2026-884/.test(expRow.why_this_lead) &&
  expRow.disposition === "new");

// --- 9. PermitStack & core retained utilities ---
t("permitStackDateParams uses date_after and date_before",
  E.permitStackDateParams("2026-01-01", "2026-12-18").date_after === "2026-01-01" &&
  E.permitStackDateParams("2026-01-01", "2026-12-18").date_before === "2026-12-18");
t("permitStackCityAlias normalizes Saint Louis -> St Louis",
  E.permitStackCityAlias("Saint Louis") === "St Louis" &&
  E.permitStackCityAlias("St. Louis") === "St Louis");
t("contractorFromPermit & keepBetterContractor preserved",
  E.contractorFromPermit({ contractor: { name: "OZARK ROOFING LLC" } }) === "OZARK ROOFING LLC" &&
  E.keepBetterContractor({ contractor: "" }, { contractor: "OZARK ROOFING LLC" }).contractor === "OZARK ROOFING LLC");
t("outcomeClass classifies agency dispositions",
  E.outcomeClass("bound") === "positive" &&
  E.outcomeClass("quoted") === "positive" &&
  E.outcomeClass("dnc") === "negative" &&
  E.outcomeClass("bad_number") === "negative");

console.log(`\n${pass} pass, ${fail} fail`);
process.exit(fail ? 1 : 0);
