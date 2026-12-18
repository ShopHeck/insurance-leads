#!/usr/bin/env python3
"""MO Insurance Desk market scout — probe Missouri target counties and
municipalities for open roofing, residential new-build, remodel, and commercial
permit datasets on Socrata and ArcGIS Hub.

Stdlib Python only. Run: python3 scripts/market_scout.py
"""
import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "mo-insurance-desk-market-scout/1.0"}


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


SSL_CTX = ssl_context()
DESC_HINTS = ("description", "work_desc", "workdesc", "scope", "permit_type",
              "permittype", "type", "class", "project_name", "subtype", "comments")
DATE_HINTS = ("issue", "issued", "date")

# Target Missouri counties and major municipalities
# (label, query_place, county)
CANDIDATES = [
    ("St. Louis County, MO",    "St Louis County",    "St. Louis"),
    ("Clayton, MO",             "Clayton",            "St. Louis"),
    ("Florissant, MO",          "Florissant",         "St. Louis"),
    ("Chesterfield, MO",        "Chesterfield",       "St. Louis"),
    ("Kirkwood, MO",            "Kirkwood",           "St. Louis"),
    ("Ballwin, MO",             "Ballwin",            "St. Louis"),
    ("Jefferson County, MO",    "Jefferson County",   "Jefferson"),
    ("Arnold, MO",              "Arnold",             "Jefferson"),
    ("Festus, MO",              "Festus",             "Jefferson"),
    ("Hillsboro, MO",           "Hillsboro",          "Jefferson"),
    ("St. Francois County, MO", "St Francois County", "St. Francois"),
    ("Farmington, MO",          "Farmington",         "St. Francois"),
    ("Park Hills, MO",          "Park Hills",         "St. Francois"),
]

PERMIT_KEYWORDS = ("ROOF", "REROOF", "NEW RESIDENTIAL", "ADDITION", "REMODEL")


def get(url, params=None, timeout=25):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
        return json.loads(r.read().decode())


def pick(names, hints, maxn=3):
    low = {n.lower(): n for n in names}
    out = []
    for h in hints:
        for ln, orig in low.items():
            if h in ln and orig not in out:
                out.append(orig)
    return out[:maxn]


def probe_socrata(domain, rid, fields):
    descs = pick(fields, DESC_HINTS)
    dates = pick(fields, DATE_HINTS, 1)
    if not descs or not dates:
        return None
    base = f"https://{domain}/resource/{rid}.json"
    where = "(" + " OR ".join(
        f"upper({d}) like '%{kw}%'" for d in descs for kw in PERMIT_KEYWORDS
    ) + ")"
    try:
        c = get(base, {"$select": "count(*)", "$where": where})
        n = int(c[0]["count"])
        if n <= 0:
            return None
        newest = get(base, {"$select": dates[0], "$where": f"{dates[0]} IS NOT NULL",
                            "$order": f"{dates[0]} DESC", "$limit": 1})
        return n, str(newest[0].get(dates[0], ""))[:10], f"{domain}/{rid}"
    except Exception:
        return None


def probe_arcgis(url, fields):
    descs = pick(fields, DESC_HINTS)
    dates = pick(fields, DATE_HINTS, 1)
    if not descs or not dates:
        return None
    q = url.rstrip("/") + "/query"
    if not q.rsplit("/", 2)[-2].isdigit():
        q = url.rstrip("/") + "/0/query"
    where = "(" + " OR ".join(
        f"UPPER({d}) LIKE '%{kw}%'" for d in descs for kw in PERMIT_KEYWORDS
    ) + ")"
    try:
        c = get(q, {"where": where, "returnCountOnly": "true", "f": "json"})
        n = int(c.get("count", 0))
        if n <= 0:
            return None
        r = get(q, {"where": f"{dates[0]} IS NOT NULL", "outFields": dates[0],
                    "orderByFields": f"{dates[0]} DESC", "resultRecordCount": 1, "f": "json"})
        feats = r.get("features") or []
        raw = feats[0]["attributes"].get(dates[0]) if feats else None
        newest = time.strftime("%Y-%m-%d", time.gmtime(raw / 1000)) if isinstance(raw, (int, float)) else str(raw or "")[:10]
        return n, newest, url.split("/rest/services/")[-1][:60]
    except Exception:
        return None


def norm(s):
    return "".join(ch for ch in s.lower() if ch.isalnum())


def scout(label, place, county):
    found = []
    tokens = {norm(place), norm(place.replace("County", "").strip())} - {""}

    def matches(domain, name):
        d, n = norm(domain), norm(name)
        return any(t in d or t in n for t in tokens)

    seen = set()
    for q in (f"{place} MO building permits", f"{place} Missouri permits"):
        try:
            d = get("https://api.us.socrata.com/api/catalog/v1",
                    {"q": q, "only": "datasets", "limit": 30})
        except Exception:
            continue
        for r in d.get("results", []):
            res = r.get("resource", {}) or {}
            rid = res.get("id")
            name = res.get("name", "") or ""
            domain = (r.get("metadata", {}) or {}).get("domain", "")
            if not rid or rid in seen or "permit" not in name.lower():
                continue
            if "demo.socrata" in domain or not matches(domain, name):
                continue
            seen.add(rid)
            p = probe_socrata(domain, rid, res.get("columns_field_name", []) or [])
            if p:
                found.append(("socrata", name, *p))
        time.sleep(0.15)

    for q in (f"building permits {place} MO", f"roofing permits {place} Missouri"):
        try:
            d = get("https://hub.arcgis.com/api/v3/datasets",
                    {"q": q, "page[size]": 20, "fields[datasets]": "name,url,source"})
        except Exception:
            continue
        for r in d.get("data", []):
            a = r.get("attributes", {}) or {}
            name, url = a.get("name", ""), a.get("url", "")
            if not url or "/rest/services" not in url or "permit" not in name.lower():
                continue
            if not matches(a.get("source", "") + url, name):
                continue
            try:
                layer = url.rstrip("/") + ("" if url.rstrip("/")[-1].isdigit() else "/0")
                meta = get(layer, {"f": "json"})
                fields = [f["name"] for f in meta.get("fields", [])]
            except Exception:
                continue
            p = probe_arcgis(url, fields)
            if p:
                found.append(("arcgis", name, *p))
        time.sleep(0.15)
    return found


def main():
    rows = []
    for label, place, county in CANDIDATES:
        try:
            found = scout(label, place, county)
        except Exception as e:
            print(f"  {label}: error {e}", file=sys.stderr)
            found = []
        if found:
            kind, name, n, newest, ref = max(found, key=lambda x: x[2])
            print(f"  {label}: VERIFIED {n:,} roof/build rows · newest {newest} · {name}", file=sys.stderr, flush=True)
            rows.append((label, county, n, newest, kind, name, ref))
        else:
            print(f"  {label}: no open permit API found (use PermitStack/Shovels or County Deeds)", file=sys.stderr, flush=True)
            rows.append((label, county, 0, "—", "—", "—", "—"))
    rows.sort(key=lambda r: (r[2] > 0, r[2]), reverse=True)
    print("\n| Jurisdiction | County | Matching permits | Newest | Kind | Dataset | Source ref |")
    print("|---|---|---|---|---|---|---|")
    for label, county, n, newest, kind, name, ref in rows:
        print(f"| {label} | {county} | {n:,} | {newest} | {kind} | {name} | {ref} |")


if __name__ == "__main__":
    main()
