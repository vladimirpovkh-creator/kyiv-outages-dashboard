#!/usr/bin/env python3
"""Archive complete published schedules; never infer missing hours."""
import datetime as dt
import json
import pathlib
import urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = ROOT / "data" / "history.json"
BACKUP = ROOT / "data" / "backup-schedule.json"
SOURCE = "https://raw.githubusercontent.com/Baskerville42/outage-data-ua/main/data/kyiv-region.json"
BACKUP_SOURCE = "https://dtek-api.svitlo-proxy.workers.dev/"
KYIV = ZoneInfo("Europe/Kyiv")
UTC = dt.timezone.utc
GROUPS = [f"GPV{i}.{j}" for i in range(1, 7) for j in (1, 2)]
HOURS = {str(i) for i in range(1, 25)}
VALUES = {"yes", "no", "first", "second"}


def fresh_stamp(value, now):
    stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not dt.timedelta(0) <= now - stamp <= dt.timedelta(hours=24):
        raise ValueError("Source timestamp is stale or in the future")
    return stamp


def validated(record):
    if not isinstance(record, dict):
        return None
    if not all(isinstance(record.get(g), dict) and set(record[g]) == HOURS
               and all(isinstance(v, str) and v in VALUES for v in record[g].values())
               for g in GROUPS):
        return None
    return {g: record[g] for g in GROUPS}


def main():
    now = dt.datetime.now(UTC)
    today = now.astimezone(KYIV).date()
    existing = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {"days": {}}
    days = dict(existing.get("days", {}))
    provenance = dict(existing.get("day_sources", {}))
    changed = set()
    primary_ok = backup_ok = False
    primary_stamp = existing.get("source_updated_at")
    try:
        req = urllib.request.Request(SOURCE, headers={"User-Agent": "KyivOutagesDashboard/1.0", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=35) as response:
            upstream = json.load(response)
        if not upstream.get("lastUpdateStatus", {}).get("ok"):
            raise ValueError("Upstream update failed")
        fresh_stamp(upstream["lastUpdated"], now)
        for key, raw in upstream.get("fact", {}).get("data", {}).items():
            try:
                day = dt.datetime.fromtimestamp(int(key), UTC).astimezone(KYIV).date().isoformat()
            except (ValueError, OverflowError, OSError):
                continue
            record = validated(raw)
            if record is None:
                continue
            primary_ok = True
            if days.get(day) != record or provenance.get(day, {}).get("kind") == "backup":
                days[day] = record
                provenance[day] = {"kind": "primary", "source": SOURCE, "source_updated_at": upstream["lastUpdated"]}
                changed.add(day)
        if primary_ok:
            primary_stamp = upstream["lastUpdated"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print("Primary unavailable/stale:", type(exc).__name__)

    try:
        backup = json.loads(BACKUP.read_text(encoding="utf-8"))
        if backup.get("source") != BACKUP_SOURCE:
            raise ValueError("Unexpected backup source")
        stamp = fresh_stamp(backup["checked_at"], now)
        checked_day = stamp.astimezone(KYIV).date()
        for day, raw in backup.get("days", {}).items():
            date = dt.date.fromisoformat(day)
            if not checked_day <= date <= min(today, checked_day + dt.timedelta(days=1)):
                continue
            record = validated(raw)
            if record is None:
                continue
            backup_ok = True
            # Only fill gaps. Never replace a previously archived primary or backup record.
            if day not in days:
                days[day] = record
                provenance[day] = {"kind": "backup", "source": BACKUP_SOURCE,
                                   "checked_at": backup["checked_at"], "official_freshness_confirmed": False}
                changed.add(day)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print("Backup unavailable/stale:", type(exc).__name__)

    if not primary_ok and not backup_ok:
        raise SystemExit("No usable source; history not modified")
    cutoff = (today - dt.timedelta(days=90)).isoformat()
    days = {k: v for k, v in sorted(days.items()) if k >= cutoff}
    provenance = {k: v for k, v in sorted(provenance.items()) if k in days}
    if changed or days != existing.get("days", {}) or not FILE.exists():
        payload = {"days": days, "day_sources": provenance, "updated_at": now.isoformat(),
                   "source": SOURCE, "source_updated_at": primary_stamp,
                   "note": "Complete 24-hour schedules for 12 groups; backup fills missing dates only. Backup official freshness is not confirmed. Published plans, not measured outages."}
        FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Validated changed days:", ",".join(sorted(changed)) or "no changes",
          "| primary:", primary_ok, "| backup:", backup_ok)


if __name__ == "__main__":
    main()
