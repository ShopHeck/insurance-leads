#!/usr/bin/env python3
"""MO Insurance Desk — source freshness watch.

Checks newest record dates for Missouri open-data sources mirrored from
BUILTIN_SOURCES in index.html. Stdlib Python only.
"""
import json
import os
import ssl
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "mo-insurance-desk-watch/1.0"}
STALE_DAYS = 45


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

SOURCES = [
    ("st_louis_county_mo", "arcgis",
     "https://maps8.stlouisco.com/arcgis/rest/services/OpenData/BuildingPermits/MapServer/0/query",
     "ISSUE_DATE"),
    ("fmcsa_mo_census", "socrata",
     "https://data.transportation.gov/resource/az4n-8mr2.json",
     "add_date"),
]


def get(url, params=None, timeout=25):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
        return json.loads(r.read().decode())


def newest_socrata(url, date_field):
    rows = get(url, {"$select": date_field, "$where": f"{date_field} IS NOT NULL AND phy_state='MO'",
                     "$order": f"{date_field} DESC", "$limit": 1})
    return str(rows[0].get(date_field, ""))[:10] if rows else None


def newest_arcgis(url, date_field):
    d = get(url, {"where": f"{date_field} IS NOT NULL", "outFields": date_field,
                  "orderByFields": f"{date_field} DESC", "resultRecordCount": 1, "f": "json"})
    feats = d.get("features") or []
    if not feats:
        return None
    raw = feats[0]["attributes"].get(date_field)
    if isinstance(raw, (int, float)):
        return time.strftime("%Y-%m-%d", time.gmtime(raw / 1000))
    return str(raw or "")[:10] or None


def main():
    today = time.strftime("%Y-%m-%d")
    lines = [f"MO INSURANCE DESK — SOURCE WATCH ({today})", ""]
    stale = dead = 0
    for slug, kind, url, date_field in SOURCES:
        try:
            newest = newest_socrata(url, date_field) if kind == "socrata" else newest_arcgis(url, date_field)
        except Exception as e:
            lines.append(f"• {slug}: ERROR — {str(e)[:70]}")
            dead += 1
            continue
        if not newest:
            lines.append(f"• {slug}: no dated rows returned")
            dead += 1
            continue
        age = (time.mktime(time.strptime(today, "%Y-%m-%d")) -
               time.mktime(time.strptime(newest, "%Y-%m-%d"))) / 86400
        flag = " ← STALE" if age > STALE_DAYS else ""
        if age > STALE_DAYS:
            stale += 1
        lines.append(f"• {slug}: newest {newest} ({int(age)}d){flag}")
    lines.append("")
    lines.append(f"{len(SOURCES) - stale - dead} fresh · {stale} stale (>{STALE_DAYS}d) · {dead} erroring.")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
