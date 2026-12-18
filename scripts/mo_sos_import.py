#!/usr/bin/env python3
"""MO Insurance Desk — Missouri Secretary of State New Business Importer.

Reads a Missouri SOS new LLC/Corp CSV or JSON export, filters to St. Louis,
Jefferson, and St. Francois counties, flags high-insurance-need trades
(contracting, roofing, trucking, hauling, logistics, landscaping, excavating,
plumbing, HVAC, electric, construction, auto, restaurant), and writes
data/mo_sos_leads.json for one-click import into index.html.

Stdlib Python only.
Usage:
  python3 scripts/mo_sos_import.py --input mo_sos_filings.csv --out data/mo_sos_leads.json
"""
import argparse
import csv
import datetime
import json
import os
import re
import sys

from fmcsa_mo_pull import TARGET_COUNTIES, add_one_year, classify_missouri_county, parse_date, pick

TRADE_PATTERNS = [
    ("roofing", re.compile(r"\b(ROOF|ROOFING|SHINGLE|GUTTER|EXTERIOR|SIDING)\b", re.I)),
    ("trucking", re.compile(r"\b(TRUCK|TRUCKING|HAULING|LOGISTICS|FREIGHT|TRANSPORT|DELIVERY|TOWING)\b", re.I)),
    ("excavating", re.compile(r"\b(EXCAVAT|GRADING|DIRT|EARTHWORK|PAVING|ASPHALT|CONCRETE)\b", re.I)),
    ("hvac", re.compile(r"\b(HVAC|HEATING|COOLING|MECHANICAL|REFRIGERATION)\b", re.I)),
    ("plumbing", re.compile(r"\b(PLUMB|PLUMBING|SEWER|DRAIN|SEPTIC)\b", re.I)),
    ("electrical", re.compile(r"\b(ELECTRIC|ELECTRICAL|WIRING|GENERATOR)\b", re.I)),
    ("landscaping", re.compile(r"\b(LANDSCAP|LAWN|TREE SERVICE|IRRIGATION|TURF|HARDSCAP)\b", re.I)),
    ("auto", re.compile(r"\b(AUTO|AUTOMOTIVE|COLLISION|BODY SHOP|TIRE|GARAGE|DIESEL)\b", re.I)),
    ("restaurant", re.compile(r"\b(RESTAURANT|CATERING|BAKERY|CAFE|GRILL|TAVERN|PIZZA|BISTRO)\b", re.I)),
    ("contracting", re.compile(r"\b(CONTRACTING|CONTRACTOR|CONSTRUCTION|BUILDERS?|REMODEL|CARPENTRY|FRAMING|PAINTING|FENCING|FLOORING)\b", re.I)),
]


def classify_trade(text):
    for name, rx in TRADE_PATTERNS:
        if rx.search(str(text or "")):
            return name
    return ""


def norm_entity(name):
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9]+", " ", str(name or "").upper())).strip()


def normalize_sos_row(raw):
    biz = str(pick(raw, ["business_name", "entity_name", "name", "corp_name", "company"])).strip()
    if not biz:
        return None
    entity_type = str(pick(raw, ["entity_type", "type", "filing_type", "corp_type"]) or "LLC").strip()
    formation_date = parse_date(pick(raw, ["formation_date", "date_formed", "filing_date", "created_date", "effective_date"]))
    charter_no = str(pick(raw, ["charter_no", "charter_number", "filing_number", "charter_id"])).strip()
    contact = str(pick(raw, ["contact_name", "registered_agent", "agent_name", "organizer", "officer_name"])).strip()
    address = str(pick(raw, ["address", "principal_address", "agent_address", "street"])).strip()
    city = str(pick(raw, ["city", "principal_city", "agent_city"])).strip()
    state = str(pick(raw, ["state", "principal_state", "agent_state"]) or "MO").strip().upper()
    zip_code = re.sub(r"\D", "", str(pick(raw, ["zip", "zip_code", "principal_zip", "agent_zip"])))[:5]
    county_raw = str(pick(raw, ["county", "county_name"])).strip()
    county = classify_missouri_county(county_raw, city, zip_code)
    desc = str(pick(raw, ["trade_category", "naics_desc", "purpose", "description"])).strip()
    trade = classify_trade(f"{biz} {desc}")
    phone = str(pick(raw, ["phone"])).strip()
    email = str(pick(raw, ["email"])).strip()

    lead_key = f"MO|BIZ|{norm_entity(biz)}"
    return {
        "lead_key": lead_key,
        "line": "commercial",
        "source": "mo_sos",
        "county": county,
        "business_name": biz,
        "contact_name": contact,
        "entity_type": entity_type,
        "formation_date": formation_date,
        "charter_no": charter_no,
        "trade_category": trade or (desc.lower() if desc else "general"),
        "address": address,
        "city": city,
        "state": state or "MO",
        "zip": zip_code,
        "phone": phone or None,
        "email": email or None,
        "phoneStatus": "found" if phone else None,
        "skipTraceNeeded": not bool(phone),
        "trigger_type": "new_mo_llc_trades" if trade else "new_mo_business",
        "trigger_date": formation_date,
        "issued_date": formation_date,
        "x_date": add_one_year(formation_date),
        "disposition": "new",
    }


def main():
    ap = argparse.ArgumentParser(description="Filter Missouri SOS new business filings for target counties.")
    ap.add_argument("--input", required=True, help="Path to MO SOS CSV or JSON export.")
    ap.add_argument("--out", default="data/mo_sos_leads.json", help="Output JSON path (default: data/mo_sos_leads.json).")
    ap.add_argument("--trades-only", action="store_true", help="Keep only high-insurance-need trade categories.")
    ap.add_argument("--all-mo", action="store_true", help="Keep non-target Missouri counties too.")
    args = ap.parse_args()

    with open(args.input, "r", encoding="utf-8-sig") as fh:
        if args.input.lower().endswith(".json"):
            data = json.load(fh)
            raw_rows = data if isinstance(data, list) else (data.get("leads") or data.get("rows") or [])
        else:
            raw_rows = list(csv.DictReader(fh))

    dedup = {}
    for raw in raw_rows:
        lead = normalize_sos_row(raw)
        if not lead:
            continue
        if not args.all_mo and lead["county"] not in TARGET_COUNTIES:
            continue
        if args.trades_only and lead["trigger_type"] != "new_mo_llc_trades":
            continue
        dedup[lead["lead_key"]] = lead

    leads = sorted(dedup.values(), key=lambda r: (r["trigger_type"] != "new_mo_llc_trades", r["formation_date"] or ""), reverse=False)
    out_dir = os.path.dirname(args.out)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "count": len(leads), "leads": leads}, fh, indent=2)
    print(f"Wrote {len(leads):,} MO SOS commercial leads to {args.out}")


if __name__ == "__main__":
    main()
