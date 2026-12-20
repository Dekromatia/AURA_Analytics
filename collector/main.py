import os
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
# DATA = ROOT / "data"
DATA = ROOT / "docs" / "data"
DATA.mkdir(exist_ok=True)

API = "https://api.lastasylumtracker.com/v1"
API_KEY = os.environ["TRACKER_API_KEY"]

ALLIANCE_ID = "50421879"
SERVER_ID = 456

PROFILE_INTERVAL = 6 * 3600
SQUAD_INTERVAL = 24 * 3600
REQUEST_DELAY = 0.3

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
log = logging.getLogger("aura")

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {API_KEY}",
    "X-API-Key": API_KEY,
    "User-Agent": "AURA-Analytics/1.0",
    "Accept": "application/json",
})


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def load_json(name, default):
    path = DATA / name
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return default


def save_json(name, value):
    path = DATA / name
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    tmp.replace(path)


def api_get(path):
    response = session.get(
        API + path,
        timeout=40
    )

    if response.status_code == 429:
        raise RuntimeError(
            f"API quota/rate limit: {response.text[:500]}"
        )

    response.raise_for_status()
    time.sleep(REQUEST_DELAY)
    return response.json()


def unwrap(data, key):
    value = data.get(key)
    return value if isinstance(value, dict) else data


def write_error(endpoint, error):
    errors = load_json("errors.json", [])
    errors.append({
        "timestamp": utc_now(),
        "endpoint": endpoint,
        "error": str(error)
    })
    save_json("errors.json", errors[-500:])


def collect_alliance():
    log.info("Fetching alliance")

    data = api_get(f"/alliances/{ALLIANCE_ID}")
    alliance = unwrap(data, "alliance")
    members = alliance.get("members", data.get("members", []))

    if not isinstance(members, list):
        raise ValueError("Invalid members list")

    timestamp = utc_now()

    snapshot = {
        "collected_at": timestamp,
        "server": SERVER_ID,
        "alliance_id": ALLIANCE_ID,
        "asOf": data.get("asOf"),
        "age_seconds": data.get("age_seconds"),
        "cached": data.get("cached"),
        "refreshing": data.get("refreshing"),
        "alliance": alliance,
        "members": members,
        "raw": data
    }

    save_json("alliance.json", snapshot)
    save_json("members.json", {
        "collected_at": timestamp,
        "members": members
    })

    history = load_json("history.json", [])
    history.append({
        "timestamp": timestamp,
        "asOf": data.get("asOf"),
        "age_seconds": data.get("age_seconds"),
        "power": alliance.get("power"),
        "members_count": len(members),
        "members": [
            {
                "uid": m.get("uid"),
                "name": m.get("name"),
                "power": m.get("power"),
                "kills": m.get("kills"),
                "active": m.get("active"),
                "daily_honor": m.get("daily_honor"),
                "daily_tech": m.get("daily_tech")
            }
            for m in members
        ]
    })

    save_json("history.json", history[-2160:])

    log.info("Alliance: %s members", len(members))
    return members


def collect_profiles(members):
    log.info("Fetching profiles")

    profiles = load_json("profiles.json", {})
    collected = utc_now()

    for i, member in enumerate(members, 1):
        uid = member.get("uid")
        if not uid:
            continue

        key = str(uid)

        try:
            data = api_get(f"/players/{uid}")
            profiles[key] = {
                "collected_at": collected,
                "member_name": member.get("name"),
                "data": data
            }
            log.info("Profile %s/%s", i, len(members))

        except Exception as exc:
            log.exception("Profile %s failed", uid)
            write_error(f"/players/{uid}", exc)

    save_json("profiles.json", profiles)


def collect_squads(members):
    log.info("Fetching squads")

    squads = load_json("squads.json", {})
    collected = utc_now()

    for i, member in enumerate(members, 1):
        uid = member.get("uid")
        if not uid:
            continue

        key = str(uid)

        try:
            data = api_get(f"/players/{uid}/squads")
            squads[key] = {
                "collected_at": collected,
                "member_name": member.get("name"),
                "data": data
            }
            log.info("Squads %s/%s", i, len(members))

        except Exception as exc:
            log.exception("Squads %s failed", uid)
            write_error(f"/players/{uid}/squads", exc)

    save_json("squads.json", squads)


def collect_quota():
    data = api_get("/quota")
    save_json("quota.json", {
        "collected_at": utc_now(),
        "data": data
    })

    quota = data.get("quota", data)
    log.info(
        "API quota: %s/%s",
        quota.get("used"),
        quota.get("limit")
    )


def main():
    state = load_json("state.json", {})
    now = time.time()

    members = collect_alliance()
    state["last_alliance"] = now

    if now - state.get("last_profiles", 0) >= PROFILE_INTERVAL:
        collect_profiles(members)
        state["last_profiles"] = now

    if now - state.get("last_squads", 0) >= SQUAD_INTERVAL:
        collect_squads(members)
        state["last_squads"] = now

    if now - state.get("last_quota", 0) >= 86400:
        try:
            collect_quota()
            state["last_quota"] = now
        except Exception as exc:
            write_error("/quota", exc)

    save_json("state.json", state)


if __name__ == "__main__":
    main()
