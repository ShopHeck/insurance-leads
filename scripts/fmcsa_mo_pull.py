#!/usr/bin/env python3
"""MO Insurance Desk — FMCSA Business Auto Lead Puller (Priority 1).

Pulls Missouri FMCSA Motor Carrier Census records (live via DOT Socrata API or
from a local FMCSA bulk/delta CSV/JSON export), filters to St. Louis County,
Jefferson County, and St. Francois County, flags high-intent commercial auto
triggers, and outputs data/mo_fmcsa_leads.json ready for one-click import into
index.html.

FMCSA rows already carry officer_1, phone, email, power_units, and total_drivers,
so every emitted record sets skipTraceNeeded=false to bypass Tracerfy/Apify spend.

Stdlib Python only.
Usage:
  python3 scripts/fmcsa_mo_pull.py
  python3 scripts/fmcsa_mo_pull.py --input raw_fmcsa_mo.csv --out data/mo_fmcsa_leads.json
"""
import argparse
import csv
import datetime
import json
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request

UA = {"User-Agent": "mo-insurance-desk-fmcsa/1.0"}
FMCSA_SOCRATA_URL = "https://data.transportation.gov/resource/az4n-8mr2.json"
# Missouri FIPS county codes in DOT FMCSA census (phy_cnty)
TARGET_COUNTY_FIPS = {"189": "St. Louis", "099": "Jefferson", "187": "St. Francois"}

CARGO_FLAGS = [
    ("crgo_genfreight", "General Freight"),
    ("crgo_household", "Household Goods"),
    ("crgo_metalsheet", "Metal/Sheets/Coils"),
    ("crgo_motoveh", "Motor Vehicles"),
    ("crgo_drivetow", "Driveaway/Towaway"),
    ("crgo_logpole", "Logs/Poles/Lumber"),
    ("crgo_bldgmat", "Building Materials"),
    ("crgo_mobilehome", "Mobile Homes"),
    ("crgo_machlrg", "Machinery/Large Objects"),
    ("crgo_produce", "Fresh Produce"),
    ("crgo_liqgas", "Liquids/Gases"),
    ("crgo_intermodal", "Intermodal"),
    ("crgo_passengers", "Passengers"),
    ("crgo_oilfield", "Oilfield"),
    ("crgo_livestock", "Livestock"),
    ("crgo_grainfeed", "Grain/Feed/Hay"),
    ("crgo_coalcoke", "Coal/Coke"),
    ("crgo_meat", "Meat"),
    ("crgo_garbage", "Garbage/Refuse"),
    ("crgo_usmail", "US Mail"),
    ("crgo_chem", "Chemicals"),
    ("crgo_drybulk", "Commodities Dry Bulk"),
    ("crgo_coldfood", "Refrigerated Food"),
    ("crgo_beverages", "Beverages"),
    ("crgo_paperprod", "Paper Products"),
    ("crgo_utility", "Utilities"),
    ("crgo_farmsupp", "Farm Supplies"),
    ("crgo_construct", "Construction"),
    ("crgo_waterwell", "Water Well"),
    ("crgo_cargoothr", "Other"),
]


def ssl_context():
    ctx = ssl.create_default_context()
    for candidate in (
        "/opt/homebrew/etc/ca-certificates/cert.pem",
        "/usr/local/etc/ca-certificates/cert.pem",
        "/etc/ssl/cert.pem",
    ):
        if os.path.isfile(candidate):
            try:
                ctx.load_verify_locations(cafile=candidate)
            except Exception:
                pass
    return ctx

TARGET_COUNTIES = ("St. Louis", "Jefferson", "St. Francois")

ST_LOUIS_COUNTY_ZIPS = {
    "63005","63011","63017","63021","63025","63026","63031","63032","63033","63034",
    "63038","63040","63042","63043","63044","63045","63074","63088",
    "63105","63114","63117","63119","63121","63122","63123","63124","63125","63126",
    "63127","63128","63129","63130","63131","63132","63133","63134","63135","63136",
    "63137","63138","63140","63141","63143","63144","63145","63146",
}
ST_LOUIS_CITY_ZIPS = {
    "63101","63102","63103","63104","63106","63107","63108","63109","63110","63111",
    "63112","63113","63115","63116","63118","63139","63147",
}
JEFFERSON_ZIPS = {
    "63010","63012","63016","63019","63020","63023","63028","63030","63041","63047",
    "63048","63049","63050","63051","63052","63053","63057","63065","63066","63070","63087",
}
ST_FRANCOIS_ZIPS = {
    "63601","63624","63626","63628","63636","63637","63640","63651","63653","63655","63664","63673",
}

ST_LOUIS_COUNTY_CITIES = {
    "CLAYTON","KIRKWOOD","WEBSTER GROVES","CHESTERFIELD","FLORISSANT","BALLWIN","MANCHESTER",
    "MARYLAND HEIGHTS","CREVE COEUR","MEHLVILLE","OAKVILLE","SUNSET HILLS","FENTON","AFFTON",
    "HAZELWOOD","BRIDGETON","UNIVERSITY CITY","WILDWOOD","EUREKA","VALLEY PARK","ELLISVILLE",
    "TOWN AND COUNTRY","LADUE","FRONTENAC","DES PERES","BRENTWOOD","MAPLEWOOD","RICHMOND HEIGHTS",
    "OLIVETTE","OVERLAND","ST ANN","ST JOHN","JENNINGS","FERGUSON","BERKELEY","BLACK JACK",
    "SPANISH LAKE","LEMAY","SAPPINGTON","CONCORD","CRESTWOOD","GLENDALE","ROCK HILL","SHREWSBURY",
    "CLARKSON VALLEY","WINCHESTER","TWIN OAKS","WOODSON TERRACE","BRECKENRIDGE HILLS","EDMUNDSON",
    "PAGEDALE","NORMANDY","DELLWOOD","GREEN PARK","PINE LAWN","NORTHWOODS",
}
JEFFERSON_CITIES = {
    "ARNOLD","FESTUS","CRYSTAL CITY","HILLSBORO","DE SOTO","DESOTO","HERCULANEUM","PEVELY",
    "IMPERIAL","BARNHART","HIGH RIDGE","HOUSE SPRINGS","CEDAR HILL","BYRNES MILL","DITTMER",
    "KIMMSWICK","ANTONIA","MAPAVILLE","HEMATITE","GRUBVILLE","MORSE MILL","FLETCHER",
    "LIGUORI","OLYMPIAN VILLAGE","PARKDALE","SCOTSDALE","HORINE","VALLES MINES","OTTO","MURPHY",
}
ST_FRANCOIS_CITIES = {
    "FARMINGTON","PARK HILLS","BONNE TERRE","DESLOGE","LEADINGTON","LEADWOOD","BISMARCK",
    "KNOB LICK","DOE RUN","FRENCH VILLAGE","IRON MOUNTAIN","ELVINS","FLAT RIVER","ESTHER",
    "RIVERMINES","TERRE DU LAC",
}


def norm_city(s):
    t = re.sub(r"[.'-]", " ", str(s or "").upper())
    t = re.sub(r"\bSAINT\b", "ST", t)
    t = re.sub(r"[^A-Z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def classify_missouri_county(county="", city="", zip_code=""):
    nc = norm_city(county)
    if nc:
        if re.search(r"\bST LOUIS CITY\b|\bCITY OF ST LOUIS\b", nc):
            return "Other MO"
        if re.search(r"\bST FRANCOIS\b", nc):
            return "St. Francois"
        if re.search(r"\bJEFFERSON\b", nc):
            return "Jefferson"
        if re.search(r"\bST LOUIS\b", nc):
            return "St. Louis"
    z = re.sub(r"\D", "", str(zip_code or ""))[:5]
    if len(z) == 5:
        if z in ST_FRANCOIS_ZIPS:
            return "St. Francois"
        if z in JEFFERSON_ZIPS:
            return "Jefferson"
        if z in ST_LOUIS_COUNTY_ZIPS:
            return "St. Louis"
        if z in ST_LOUIS_CITY_ZIPS:
            return "Other MO"
    c = norm_city(city)
    if c in ST_FRANCOIS_CITIES:
        return "St. Francois"
    if c in JEFFERSON_CITIES:
        return "Jefferson"
    if c in ST_LOUIS_COUNTY_CITIES:
        return "St. Louis"
    return "Other MO"


def parse_date(val):
    s = str(val or "").strip()
    if not s:
        return ""
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return s[:10]
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    m = re.match(r"^(\d{4})(\d{2})(\d{2})$", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return ""


def add_one_year(iso_date):
    if not iso_date:
        return ""
    try:
        dt = datetime.date.fromisoformat(iso_date)
    except ValueError:
        return ""
    try:
        return dt.replace(year=dt.year + 1).isoformat()
    except ValueError:
        return dt.replace(year=dt.year + 1, day=28).isoformat()


def days_between(from_iso, to_iso):
    if not from_iso or not to_iso:
        return None
    try:
        a = datetime.date.fromisoformat(from_iso)
        b = datetime.date.fromisoformat(to_iso)
        return (b - a).days
    except ValueError:
        return None


def pick(row, keys):
    low = {k.lower(): v for k, v in row.items()}
    for k in keys:
        v = row.get(k)
        if v not in (None, ""):
            return v
        v2 = low.get(k.lower())
        if v2 not in (None, ""):
            return v2
    return ""


def to_int(val):
    try:
        return int(float(str(val or "0").strip()))
    except ValueError:
        return 0


def normalize_carrier(row, today_iso):
    usdot = re.sub(r"\D", "", str(pick(row, ["dot_number", "usdot", "usdot_number"])))
    biz = str(pick(row, ["legal_name", "business_name", "dba_name", "carrier_name"])).strip()
    if not usdot and not biz:
        return None

    state = str(pick(row, ["phy_state", "state"]) or "MO").strip().upper()
    if state and state != "MO":
        return None

    city = str(pick(row, ["phy_city", "city"])).strip()
    zip_code = re.sub(r"\D", "", str(pick(row, ["phy_zip", "zip", "zip_code"])))[:5]
    county_raw = str(pick(row, ["phy_county", "county"])).strip()
    fips_raw = str(pick(row, ["phy_cnty"])).strip().zfill(3) if pick(row, ["phy_cnty"]) else ""
    county = TARGET_COUNTY_FIPS.get(fips_raw) or classify_missouri_county(county_raw, city, zip_code)

    officer = str(pick(row, ["company_officer_1", "officer_1", "contact_name"])).strip()
    phone = str(pick(row, ["phone", "telephone"])).strip()
    email = str(pick(row, ["email_address", "email"])).strip()
    address = str(pick(row, ["phy_street", "address", "street"])).strip()

    power_units = to_int(pick(row, ["power_units", "nbr_power_unit"]))
    total_drivers = to_int(pick(row, ["total_drivers", "driver_total"]))
    cdl_drivers = to_int(pick(row, ["total_cdl", "cdl_drivers"]))
    mc_number = str(pick(row, ["mc_number", "docket_number", "docket1"])).strip()
    carrier_op = str(pick(row, ["carrier_operation", "carrier_op"])).strip()
    authority_status = str(pick(row, ["classdef", "authority_status", "common_stat", "status_code"])).strip()
    cargo_types = str(pick(row, ["cargo_types", "cargo_carried"])).strip()
    if not cargo_types:
        cargo_types = ", ".join(label for col, label in CARGO_FLAGS if str(row.get(col) or "").upper() == "X")

    pending_cancel = parse_date(pick(row, ["pending_cancel_date", "cancel_effective_date", "cancel_date"]))
    renewal_date = parse_date(pick(row, ["renewal_date", "insurance_renewal_date", "policy_renewal_date", "x_date"]))
    reg_date = parse_date(pick(row, ["add_date", "registration_date", "mcs150_date", "authority_grant_date"]))

    cancel_days = days_between(today_iso, pending_cancel)
    renew_days = days_between(today_iso, renewal_date)
    reg_age = days_between(reg_date, today_iso)

    trigger_type = "fmcsa_carrier"
    trigger_date = reg_date or pending_cancel or renewal_date or today_iso
    if cancel_days is not None and 0 <= cancel_days <= 30:
        trigger_type = "fmcsa_pending_cancel"
        trigger_date = pending_cancel
    elif (reg_age is not None and 0 <= reg_age <= 45) or ("pending" in authority_status.lower()):
        trigger_type = "fmcsa_new_usdot"
        trigger_date = reg_date or today_iso
    elif renew_days is not None and 0 <= renew_days <= 90:
        trigger_type = "fmcsa_renewal_window"
        trigger_date = renewal_date

    x_date = pending_cancel or renewal_date or add_one_year(reg_date) or ""
    lead_key = f"MO|DOT|{usdot}" if usdot else f"MO|DOT|{re.sub(r'[^A-Z0-9]+', ' ', biz.upper()).strip()}"

    return {
        "lead_key": lead_key,
        "line": "business_auto",
        "source": "fmcsa_mo",
        "county": county,
        "usdot": usdot,
        "mc_number": mc_number,
        "business_name": biz,
        "contact_name": officer,
        "phone": phone or None,
        "email": email or None,
        "phoneStatus": "found" if phone else None,
        "phoneSource": "fmcsa" if phone else None,
        "skipTraceNeeded": False,
        "address": address,
        "city": city,
        "state": "MO",
        "zip": zip_code,
        "power_units": power_units,
        "total_drivers": total_drivers,
        "cdl_drivers": cdl_drivers,
        "carrier_op": carrier_op,
        "authority_status": authority_status,
        "pending_cancel_date": pending_cancel,
        "renewal_date": renewal_date,
        "cargo_types": cargo_types,
        "trigger_type": trigger_type,
        "trigger_date": trigger_date,
        "issued_date": trigger_date,
        "x_date": x_date,
        "disposition": "new",
    }


def fetch_live_fmcsa(limit=2000, app_token="", all_mo=False):
    rows = []
    offset = 0
    page_size = min(1000, limit)
    headers = dict(UA)
    if app_token:
        headers["X-App-Token"] = app_token
    where = "phy_state='MO' AND status_code='A'"
    if not all_mo:
        where += " AND phy_cnty IN ('189','099','187')"
    ctx = ssl_context()
    while len(rows) < limit:
        params = {
            "$where": where,
            "$order": "add_date DESC",
            "$limit": min(page_size, limit - len(rows)),
            "$offset": offset,
        }
        url = FMCSA_SOCRATA_URL + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
            batch = json.loads(resp.read().decode("utf-8"))
        if not isinstance(batch, list) or not batch:
            break
        rows.extend(batch)
        if len(batch) < page_size:
            break
        offset += len(batch)
    return rows


def load_local_file(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        if path.lower().endswith(".json"):
            data = json.load(fh)
            if isinstance(data, list):
                return data
            return data.get("leads") or data.get("rows") or data.get("carriers") or []
        return list(csv.DictReader(fh))


def main():
    ap = argparse.ArgumentParser(description="Pull and filter Missouri FMCSA business auto leads.")
    ap.add_argument("--input", help="Optional local FMCSA bulk/delta CSV or JSON file (skips live API).")
    ap.add_argument("--out", default="data/mo_fmcsa_leads.json", help="Output JSON path (default: data/mo_fmcsa_leads.json).")
    ap.add_argument("--limit", type=int, default=2000, help="Max rows to fetch in live API mode (default: 2000).")
    ap.add_argument("--app-token", default=os.environ.get("SOCRATA_APP_TOKEN", ""), help="Optional Socrata app token.")
    ap.add_argument("--all-mo", action="store_true", help="Keep non-target Missouri counties too.")
    ap.add_argument("--today", default=datetime.date.today().isoformat(), help="Override reference date YYYY-MM-DD.")
    args = ap.parse_args()

    if args.input:
        raw_rows = load_local_file(args.input)
        print(f"Loaded {len(raw_rows):,} rows from {args.input}", file=sys.stderr)
    else:
        print(f"Fetching up to {args.limit:,} MO FMCSA rows from DOT Socrata...", file=sys.stderr)
        raw_rows = fetch_live_fmcsa(limit=args.limit, app_token=args.app_token, all_mo=args.all_mo)
        print(f"Fetched {len(raw_rows):,} MO rows from DOT Socrata", file=sys.stderr)

    dedup = {}
    for raw in raw_rows:
        lead = normalize_carrier(raw, args.today)
        if not lead:
            continue
        if not args.all_mo and lead["county"] not in TARGET_COUNTIES:
            continue
        dedup[lead["lead_key"]] = lead

    leads = sorted(
        dedup.values(),
        key=lambda r: (
            0 if r["trigger_type"] == "fmcsa_pending_cancel"
            else 1 if r["trigger_type"] == "fmcsa_new_usdot"
            else 2 if r["trigger_type"] == "fmcsa_renewal_window"
            else 3,
            -(r["power_units"] or 0),
        ),
    )

    out_dir = os.path.dirname(args.out)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    payload = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_counties": list(TARGET_COUNTIES),
        "count": len(leads),
        "leads": leads,
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    by_county = {}
    by_trigger = {}
    for l in leads:
        by_county[l["county"]] = by_county.get(l["county"], 0) + 1
        by_trigger[l["trigger_type"]] = by_trigger.get(l["trigger_type"], 0) + 1
    print(f"Wrote {len(leads):,} leads to {args.out}")
    print(f"  Counties: {by_county}")
    print(f"  Triggers: {by_trigger}")


if __name__ == "__main__":
    main()
