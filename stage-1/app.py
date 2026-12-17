"""Exposure service implementation."""
from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse, parse_qs


@dataclass
class Version:
    major: int
    minor: int
    patch: int

    def __lt__(self, other: "Version") -> bool:
        return (self.major, self.minor, self.patch) < (other.major, other.minor, other.patch)

    def __le__(self, other: "Version") -> bool:
        return (self.major, self.minor, self.patch) <= (other.major, other.minor, other.patch)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return False
        return (self.major, self.minor, self.patch) == (other.major, other.minor, other.patch)

    def __hash__(self) -> int:
        return hash((self.major, self.minor, self.patch))

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"

    @classmethod
    def parse(cls, s: str) -> "Version | None":
        if not re.fullmatch(r"(0|[1-9]\d{0,8})\.(0|[1-9]\d{0,8})\.(0|[1-9]\d{0,8})", s):
            return None
        parts = s.split(".")
        return cls(int(parts[0]), int(parts[1]), int(parts[2]))


@dataclass
class Range:
    introduced: Version | None
    fixed: Version | None

    def contains(self, version: Version) -> bool:
        if self.introduced is not None and version < self.introduced:
            return False
        if self.fixed is not None and version >= self.fixed:
            return False
        return True

    def to_dict(self) -> dict:
        return {
            "introduced": str(self.introduced) if self.introduced else None,
            "fixed": str(self.fixed) if self.fixed else None,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Range | None":
        introduced = Version.parse(d["introduced"]) if d.get("introduced") else None
        fixed = Version.parse(d["fixed"]) if d.get("fixed") else None
        if introduced is not None and fixed is not None and not (introduced < fixed):
            return None
        return cls(introduced, fixed)


@dataclass
class Release:
    package: str
    version: Version
    day: int

    def to_dict(self) -> dict:
        return {"package": self.package, "version": str(self.version), "day": self.day}


@dataclass
class Advisory:
    advisory_id: str
    package: str
    ranges: list[Range]
    severity: int
    likelihood: int
    published_day: int
    exploited_day: int | None = None

    def to_dict(self) -> dict:
        return {
            "advisory_id": self.advisory_id,
            "package": self.package,
            "ranges": [r.to_dict() for r in self.ranges],
            "severity": self.severity,
            "likelihood": self.likelihood,
            "published_day": self.published_day,
            "exploited_day": self.exploited_day,
        }

    def contains_version(self, version: Version) -> bool:
        return any(r.contains(version) for r in self.ranges)


@dataclass
class Deployment:
    deployment_id: str
    team_id: str
    criticality: int
    windows: list[int]
    packages: dict[str, Version] = field(default_factory=dict)
    last_scan_day: int | None = None
    criticality_history: list[tuple[int, int]] = field(default_factory=list)
    windows_history: list[tuple[int, list[int]]] = field(default_factory=list)

    def get_criticality_on_day(self, day: int) -> int:
        for d, c in reversed(self.criticality_history):
            if d <= day:
                return c
        return self.criticality

    def get_windows_on_day(self, day: int) -> list[int]:
        for d, w in reversed(self.windows_history):
            if d <= day:
                return w
        return self.windows

    def is_in_window(self, day: int) -> bool:
        return (day % 7) in self.get_windows_on_day(day)

    def to_dict(self, day: int | None = None) -> dict:
        if day is None:
            day = STATE["highest_day"]
        packages = [{"package": k, "version": str(v)} for k, v in sorted(self.packages.items())]
        return {
            "deployment_id": self.deployment_id,
            "team_id": self.team_id,
            "criticality": self.get_criticality_on_day(day),
            "windows": self.get_windows_on_day(day),
            "packages": packages,
            "last_scan_day": self.last_scan_day,
        }


@dataclass
class Exposure:
    deployment_id: str
    advisory_id: str
    package: str
    version: Version
    opened_day: int
    fix_by: int
    exploited: bool
    overdue: bool

    def to_dict(self) -> dict:
        return {
            "deployment_id": self.deployment_id,
            "advisory_id": self.advisory_id,
            "package": self.package,
            "version": str(self.version),
            "opened_day": self.opened_day,
            "fix_by": self.fix_by,
            "exploited": self.exploited,
            "overdue": self.overdue,
        }

    def sort_key(self) -> tuple[str, str]:
        return (self.deployment_id, self.advisory_id)


@dataclass
class Plan:
    day: int
    slots: int
    upgrades: list[dict]

    def to_dict(self) -> dict:
        return {"day": self.day, "slots": self.slots, "upgrades": self.upgrades}


@dataclass
class Team:
    team_id: str
    token: str


STATE_FILE = "/data/state.json"

STATE: dict[str, Any] = {
    "teams": {},
    "deployments": {},
    "releases": {},
    "releases_by_package": {},
    "advisories": {},
    "exposures": {},
    "plans": {},
    "feed_token": "",
    "scanner_token": "",
    "ops_token": "",
    "highest_day": 0,
    "idempotency_keys": {},
    "all_tokens_ever": set(),
}


def save_state():
    data = {
        "teams": {tid: {"team_id": t.team_id, "token": t.token} for tid, t in STATE["teams"].items()},
        "deployments": {
            did: {
                "deployment_id": d.deployment_id,
                "team_id": d.team_id,
                "criticality": d.criticality,
                "windows": d.windows,
                "packages": {k: str(v) for k, v in d.packages.items()},
                "last_scan_day": d.last_scan_day,
                "criticality_history": d.criticality_history,
                "windows_history": d.windows_history,
            }
            for did, d in STATE["deployments"].items()
        },
        "releases": {k: r.to_dict() for k, r in STATE["releases"].items()},
        "advisories": {k: a.to_dict() for k, a in STATE["advisories"].items()},
        "exposure_keys": {
            did: {aid: {"o": exp.opened_day, "f": exp.fix_by} for aid, exp in exps.items()}
            for did, exps in STATE["exposures"].items()
        },
        "feed_token": STATE["feed_token"],
        "scanner_token": STATE["scanner_token"],
        "ops_token": STATE["ops_token"],
        "highest_day": STATE["highest_day"],
    }
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, STATE_FILE)


def load_state():
    if not os.path.exists(STATE_FILE):
        return
    with open(STATE_FILE, "r") as f:
        data = json.load(f)

    STATE["teams"] = {tid: Team(t["team_id"], t["token"]) for tid, t in data.get("teams", {}).items()}
    STATE["deployments"] = {}
    for did, d in data.get("deployments", {}).items():
        dep = Deployment(
            deployment_id=d["deployment_id"],
            team_id=d["team_id"],
            criticality=d.get("criticality", 1),
            windows=d.get("windows", [0]),
        )
        dep.packages = {k: Version.parse(v) for k, v in d.get("packages", {}).items()}
        dep.last_scan_day = d.get("last_scan_day")
        dep.criticality_history = d.get("criticality_history", [])
        dep.windows_history = d.get("windows_history", [])
        highest_day = data.get("highest_day", 0)
        dep.criticality = dep.get_criticality_on_day(highest_day)
        dep.windows = dep.get_windows_on_day(highest_day)
        STATE["deployments"][did] = dep

    STATE["releases"] = {k: Release(r["package"], Version.parse(r["version"]), r["day"]) for k, r in data.get("releases", {}).items()}
    STATE["releases_by_package"] = {}
    for r in STATE["releases"].values():
        if r.package not in STATE["releases_by_package"]:
            STATE["releases_by_package"][r.package] = []
        STATE["releases_by_package"][r.package].append(r)
    for pkg_releases in STATE["releases_by_package"].values():
        pkg_releases.sort(key=lambda r: r.version)
    STATE["advisories"] = {}
    for k, a in data.get("advisories", {}).items():
        ranges = [Range.from_dict(r) for r in a["ranges"]]
        if any(r is None for r in ranges):
            continue
        adv = Advisory(
            advisory_id=a["advisory_id"],
            package=a["package"],
            ranges=ranges,
            severity=a["severity"],
            likelihood=a["likelihood"],
            published_day=a["published_day"],
            exploited_day=a.get("exploited_day"),
        )
        STATE["advisories"][k] = adv

    STATE["exposures"] = {}
    STATE["plans"] = {}

    update_all_exposures(data.get("highest_day", 0))

    saved_exposure_keys = data.get("exposure_keys", {})
    for did, exps in saved_exposure_keys.items():
        if did in STATE["exposures"]:
            for aid, key_data in exps.items():
                if aid in STATE["exposures"][did]:
                    exp = STATE["exposures"][did][aid]
                    exp.opened_day = key_data.get("o", key_data.get("opened_day", 0))
                    exp.fix_by = key_data.get("f", key_data.get("fix_by", 0))
                    exp.overdue = STATE["highest_day"] > exp.fix_by

    STATE["feed_token"] = data.get("feed_token", "")
    STATE["scanner_token"] = data.get("scanner_token", "")
    STATE["ops_token"] = data.get("ops_token", "")
    STATE["highest_day"] = data.get("highest_day", 0)
    STATE["idempotency_keys"] = {}
    STATE["all_tokens_ever"] = set(data.get("all_tokens_ever", []))

    update_all_exposures(STATE["highest_day"])
    update_deployments_for_day(STATE["highest_day"])


def validate_package_name(name: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name))


def validate_id(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", name))


def compute_fix_by(opened_day: int, severity: int) -> int:
    if severity >= 90:
        return opened_day + 7
    elif severity >= 70:
        return opened_day + 30
    elif severity >= 40:
        return opened_day + 90
    else:
        return opened_day + 180


def update_exposures_for_deployment(deployment: Deployment, day: int):
    dep_exposures = STATE["exposures"].get(deployment.deployment_id, {})
    current_packages = deployment.packages
    advisories = STATE["advisories"]

    new_exposures = {}

    for advisory in advisories.values():
        if advisory.package not in current_packages:
            continue
        version = current_packages[advisory.package]
        if advisory.contains_version(version):
            key = advisory.advisory_id
            existing = dep_exposures.get(key)
            if existing:
                existing.version = version
                new_exposures[key] = existing
            else:
                fix_by = compute_fix_by(day, advisory.severity)
                exploited = advisory.exploited_day is not None and advisory.exploited_day <= day
                overdue = STATE["highest_day"] > fix_by
                new_exposures[key] = Exposure(
                    deployment_id=deployment.deployment_id,
                    advisory_id=advisory.advisory_id,
                    package=advisory.package,
                    version=version,
                    opened_day=day,
                    fix_by=fix_by,
                    exploited=exploited,
                    overdue=overdue,
                )

    STATE["exposures"][deployment.deployment_id] = new_exposures


def update_all_exposures(day: int):
    for deployment in STATE["deployments"].values():
        update_exposures_for_deployment(deployment, day)

    for dep_id, exposures in STATE["exposures"].items():
        for exp in exposures.values():
            exp.exploited = STATE["advisories"][exp.advisory_id].exploited_day is not None and \
                STATE["advisories"][exp.advisory_id].exploited_day <= STATE["highest_day"]
            exp.overdue = STATE["highest_day"] > exp.fix_by


def update_deployments_for_day(day: int):
    for deployment in STATE["deployments"].values():
        deployment.criticality = deployment.get_criticality_on_day(day)
        deployment.windows = deployment.get_windows_on_day(day)


def check_idempotency(caller: str, key: str, path: str, body: dict) -> tuple[bool, dict | None]:
    if caller not in STATE["idempotency_keys"]:
        STATE["idempotency_keys"][caller] = {}
    if key in STATE["idempotency_keys"][caller]:
        stored = STATE["idempotency_keys"][caller][key]
        if stored["path"] != path or stored["body"] != body:
            return False, None
        return True, stored["response"]
    return False, None


def store_idempotency(caller: str, key: str, path: str, body: dict, response: dict):
    if caller not in STATE["idempotency_keys"]:
        STATE["idempotency_keys"][caller] = {}
    STATE["idempotency_keys"][caller][key] = {"path": path, "body": body, "response": response}


def get_caller_from_token(token: str) -> str | None:
    if token == STATE["feed_token"]:
        return "feed"
    if token == STATE["scanner_token"]:
        return "scanner"
    if token == STATE["ops_token"]:
        return "ops"
    for team in STATE["teams"].values():
        if team.token == token:
            return f"team:{team.team_id}"
    return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_json(self, status: int, payload: Any) -> None:
        body = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(status)
        if body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def fail(self, status: int, code: str, message: str | None = None) -> None:
        self.send_json(status, {"error": {"code": code, "message": message or code}})

    def body(self) -> dict | None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except ValueError:
            return None

    def require_token(self, allowed_callers: list[str]) -> tuple[str, str] | None:
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            self.fail(401, "unauthenticated")
            return None
        token = auth[7:]
        caller = get_caller_from_token(token)
        if caller is None:
            self.fail(401, "unauthenticated")
            return None
        caller_type = caller.split(":")[0]
        if caller_type not in allowed_callers:
            self.fail(403, "forbidden")
            return None
        return caller, token

    def check_stale_time(self, day: int) -> bool:
        if day < STATE["highest_day"]:
            self.fail(409, "stale_time")
            return False
        return True

    def check_idempotency_key(self, caller: str, path: str, body: dict) -> dict | None:
        key = self.headers.get("Idempotency-Key", "")
        if not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return None
        repeated, response = check_idempotency(caller, key, path, body)
        if repeated:
            return response
        return None

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PATCH(self):
        self.route("PATCH")

    def route(self, method: str):
        path = urlparse(self.path).path.rstrip("/") or "/"
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)

        if method == "GET" and path == "/health":
            return self.send_json(200, {"status": "ok"})

        if method == "POST" and path == "/_test/reset":
            return self.handle_reset()

        if method == "GET" and path == "/_test/export":
            return self.handle_export()

        if method == "POST" and path == "/_test/import":
            return self.handle_import()

        if method == "POST" and path == "/tokens":
            return self.handle_tokens()

        if method == "POST" and path == "/releases":
            return self.handle_releases()

        if method == "POST" and path == "/advisories":
            return self.handle_advisories()

        if method == "POST" and path.startswith("/advisories/") and path.endswith("/exploited"):
            advisory_id = path[len("/advisories/"):-len("/exploited")]
            return self.handle_advisory_exploited(advisory_id)

        if method == "GET" and path.startswith("/advisories/"):
            advisory_id = path[len("/advisories/"):]
            return self.handle_advisory_get(advisory_id)

        if method == "POST" and path.startswith("/deployments/") and path.endswith("/scans"):
            deployment_id = path[len("/deployments/"):-len("/scans")]
            return self.handle_scan(deployment_id)

        if method == "GET" and path.startswith("/deployments/"):
            deployment_id = path[len("/deployments/"):]
            return self.handle_deployment_get(deployment_id)

        if method == "POST" and path.startswith("/deployments/") and path.endswith("/changes"):
            deployment_id = path[len("/deployments/"):-len("/changes")]
            return self.handle_deployment_changes(deployment_id)

        if method == "GET" and path == "/exposures":
            return self.handle_exposures(query)

        if method == "POST" and path == "/plans":
            return self.handle_plans()

        if method == "GET" and path == "/summary":
            return self.handle_summary()

        return self.fail(501, "not_implemented")

    def handle_reset(self):
        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")
        required = ["teams", "deployments", "feed_token", "scanner_token", "ops_token"]
        if not all(k in data for k in required):
            return self.fail(422, "validation_failed")
        if any(k not in required for k in data):
            return self.fail(422, "validation_failed")

        teams = data["teams"]
        deployments = data["deployments"]
        feed_token = data["feed_token"]
        scanner_token = data["scanner_token"]
        ops_token = data["ops_token"]

        if not all(isinstance(t, dict) and "team_id" in t and "token" in t for t in teams):
            return self.fail(422, "validation_failed")
        if not all(isinstance(d, dict) and all(k in d for k in ["deployment_id", "team_id", "criticality", "windows"]) for d in deployments):
            return self.fail(422, "validation_failed")

        team_ids = {t["team_id"] for t in teams}
        tokens = [t["token"] for t in teams] + [feed_token, scanner_token, ops_token]
        if len(tokens) != len(set(tokens)) or any(not t for t in tokens):
            return self.fail(422, "validation_failed")
        if not all(validate_id(t["team_id"]) for t in teams):
            return self.fail(422, "validation_failed")

        for d in deployments:
            if d["team_id"] not in team_ids:
                return self.fail(422, "validation_failed")
            if not validate_id(d["deployment_id"]):
                return self.fail(422, "validation_failed")
            if not isinstance(d["criticality"], int) or not (1 <= d["criticality"] <= 5):
                return self.fail(422, "validation_failed")
            windows = d["windows"]
            if not isinstance(windows, list) or len(windows) == 0 or len(windows) != len(set(windows)):
                return self.fail(422, "validation_failed")
            if not all(isinstance(w, int) and 0 <= w <= 6 for w in windows):
                return self.fail(422, "validation_failed")

        STATE.clear()
        STATE["teams"] = {t["team_id"]: Team(t["team_id"], t["token"]) for t in teams}
        STATE["deployments"] = {}
        for d in deployments:
            dep = Deployment(
                deployment_id=d["deployment_id"],
                team_id=d["team_id"],
                criticality=d["criticality"],
                windows=d["windows"],
            )
            dep.criticality_history = [(0, d["criticality"])]
            dep.windows_history = [(0, d["windows"].copy())]
            STATE["deployments"][d["deployment_id"]] = dep
        STATE["releases"] = {}
        STATE["releases_by_package"] = {}
        STATE["advisories"] = {}
        STATE["exposures"] = {}
        STATE["plans"] = {}
        STATE["feed_token"] = feed_token
        STATE["scanner_token"] = scanner_token
        STATE["ops_token"] = ops_token
        STATE["highest_day"] = 0
        STATE["idempotency_keys"] = {}
        STATE["all_tokens_ever"] = set(tokens)

        update_deployments_for_day(STATE["highest_day"])

        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
        save_state()
        return self.send_json(204, None)

    def handle_export(self):
        caller_token = self.headers.get("Authorization", "")
        if not caller_token.startswith("Bearer ") or caller_token[7:] != STATE["ops_token"]:
            return self.fail(401, "unauthenticated")

        export_data = {
            "teams": [{"team_id": t.team_id, "token": t.token} for t in STATE["teams"].values()],
            "deployments": [
                {
                    "deployment_id": d.deployment_id,
                    "team_id": d.team_id,
                    "criticality": d.criticality,
                    "windows": d.windows,
                }
                for d in STATE["deployments"].values()
            ],
            "feed_token": STATE["feed_token"],
            "scanner_token": STATE["scanner_token"],
            "ops_token": STATE["ops_token"],
            "releases": [r.to_dict() for r in STATE["releases"].values()],
            "advisories": [a.to_dict() for a in STATE["advisories"].values()],
            "exposures": [
                exp.to_dict()
                for exps in STATE["exposures"].values()
                for exp in exps.values()
            ],
            "plans": [p.to_dict() for p in STATE["plans"].values()],
            "highest_day": STATE["highest_day"],
            "idempotency_keys": {
                caller: [
                    {"key": k, "path": v["path"], "body": v["body"], "response": v["response"]}
                    for k, v in keys.items()
                ]
                for caller, keys in STATE["idempotency_keys"].items()
            },
            "all_tokens_ever": list(STATE["all_tokens_ever"]),
            "deployment_criticality_history": {
                d.deployment_id: d.criticality_history for d in STATE["deployments"].values()
            },
            "deployment_windows_history": {
                d.deployment_id: d.windows_history for d in STATE["deployments"].values()
            },
        }
        return self.send_json(200, export_data)

    def handle_import(self):
        caller_token = self.headers.get("Authorization", "")
        if not caller_token.startswith("Bearer ") or caller_token[7:] != STATE["ops_token"]:
            return self.fail(401, "unauthenticated")

        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")

        try:
            STATE.clear()
            STATE["teams"] = {t["team_id"]: Team(t["team_id"], t["token"]) for t in data["teams"]}
            STATE["deployments"] = {}
            highest_day = data.get("highest_day", 0)
            for d in data["deployments"]:
                dep = Deployment(
                    deployment_id=d["deployment_id"],
                    team_id=d["team_id"],
                    criticality=d["criticality"],
                    windows=d["windows"],
                )
                if "criticality_history" in data.get("deployment_criticality_history", {}):
                    dep.criticality_history = data["deployment_criticality_history"][d["deployment_id"]]
                if "windows_history" in data.get("deployment_windows_history", {}):
                    dep.windows_history = data["deployment_windows_history"][d["deployment_id"]]
                dep.criticality = dep.get_criticality_on_day(highest_day)
                dep.windows = dep.get_windows_on_day(highest_day)
                STATE["deployments"][d["deployment_id"]] = dep

            STATE["feed_token"] = data["feed_token"]
            STATE["scanner_token"] = data["scanner_token"]
            STATE["ops_token"] = data["ops_token"]
            STATE["releases"] = {
                f"{r['package']}:{r['version']}": Release(r["package"], Version.parse(r["version"]), r["day"])
                for r in data["releases"]
            }
            STATE["advisories"] = {}
            for a in data["advisories"]:
                ranges = [Range.from_dict(r) for r in a["ranges"]]
                if any(r is None for r in ranges):
                    return self.fail(422, "validation_failed")
                adv = Advisory(
                    advisory_id=a["advisory_id"],
                    package=a["package"],
                    ranges=ranges,
                    severity=a["severity"],
                    likelihood=a["likelihood"],
                    published_day=a["published_day"],
                    exploited_day=a.get("exploited_day"),
                )
                STATE["advisories"][adv.advisory_id] = adv

            STATE["exposures"] = {}
            for e in data.get("exposures", []):
                dep_id = e["deployment_id"]
                if dep_id not in STATE["exposures"]:
                    STATE["exposures"][dep_id] = {}
                exp = Exposure(
                    deployment_id=e["deployment_id"],
                    advisory_id=e["advisory_id"],
                    package=e["package"],
                    version=Version.parse(e["version"]),
                    opened_day=e["opened_day"],
                    fix_by=e["fix_by"],
                    exploited=e["exploited"],
                    overdue=e["overdue"],
                )
                STATE["exposures"][dep_id][e["advisory_id"]] = exp

            STATE["plans"] = {
                p["day"]: Plan(p["day"], p["slots"], p["upgrades"])
                for p in data["plans"]
            }
            STATE["highest_day"] = data["highest_day"]
            STATE["idempotency_keys"] = {}
            for caller, keys in data.get("idempotency_keys", {}).items():
                STATE["idempotency_keys"][caller] = {}
                for k in keys:
                    STATE["idempotency_keys"][caller][k["key"]] = {
                        "path": k["path"],
                        "body": k["body"],
                        "response": k["response"],
                    }
            STATE["all_tokens_ever"] = set(data.get("all_tokens_ever", []))

            update_deployments_for_day(STATE["highest_day"])
        except Exception:
            return self.fail(422, "validation_failed")

        return self.send_json(204, None)

    def handle_tokens(self):
        caller_info = self.require_token(["ops"])
        if not caller_info:
            return
        caller, _ = caller_info

        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")

        if "day" not in data or not isinstance(data["day"], int) or data["day"] < 0:
            return self.fail(422, "validation_failed")
        day = data["day"]

        if not self.check_stale_time(day):
            return

        repeated = self.check_idempotency_key(caller, "/tokens", data)
        if repeated is not None:
            return self.send_json(repeated["status"], repeated["body"])

        role_keys = ["role", "feed", "scanner"]
        role_count = sum(1 for k in role_keys if k in data)
        has_team_id = "team_id" in data

        if role_count == 0 and not has_team_id:
            return self.fail(422, "validation_failed")
        if role_count > 1:
            return self.fail(422, "validation_failed")

        new_token = data.get("token")
        if not new_token or not isinstance(new_token, str):
            return self.fail(422, "validation_failed")

        if new_token in STATE["all_tokens_ever"]:
            return self.fail(409, "token_taken")

        target = None
        team_id = None
        if "role" in data:
            role = data["role"]
            if role not in ["feed", "scanner", "team"]:
                return self.fail(422, "validation_failed")
            if role == "feed":
                target = "feed"
                STATE["feed_token"] = new_token
            elif role == "scanner":
                target = "scanner"
                STATE["scanner_token"] = new_token
            else:
                if not has_team_id:
                    return self.fail(422, "validation_failed")
                team_id = data["team_id"]
                if team_id not in STATE["teams"]:
                    return self.fail(404, "not_found")
                target = f"team:{team_id}"
                STATE["teams"][team_id].token = new_token
        elif "feed" in data:
            target = "feed"
            STATE["feed_token"] = new_token
        elif "scanner" in data:
            target = "scanner"
            STATE["scanner_token"] = new_token
        else:
            team_id = data["team_id"]
            if team_id not in STATE["teams"]:
                return self.fail(404, "not_found")
            target = f"team:{team_id}"
            STATE["teams"][team_id].token = new_token

        STATE["all_tokens_ever"].add(new_token)
        STATE["highest_day"] = max(STATE["highest_day"], day)
        update_deployments_for_day(STATE["highest_day"])

        response = {"token": {"team_id": team_id, "day": day}}
        store_idempotency(caller, self.headers.get("Idempotency-Key", ""), "/tokens", data, {"status": 200, "body": response})
        save_state()
        return self.send_json(200, response)

    def handle_releases(self):
        caller_info = self.require_token(["feed"])
        if not caller_info:
            return
        caller, _ = caller_info

        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")

        required = ["package", "version", "day"]
        if not all(k in data for k in required) or any(k not in required for k in data):
            return self.fail(422, "validation_failed")

        package = data["package"]
        version_str = data["version"]
        day = data["day"]

        if not isinstance(package, str) or not validate_package_name(package):
            return self.fail(422, "validation_failed")
        if not isinstance(version_str, str):
            return self.fail(422, "validation_failed")
        version = Version.parse(version_str)
        if version is None:
            return self.fail(422, "validation_failed")
        if not isinstance(day, int) or day < 0:
            return self.fail(422, "validation_failed")

        if not self.check_stale_time(day):
            return

        repeated = self.check_idempotency_key(caller, "/releases", data)
        if repeated is not None:
            return self.send_json(repeated["status"], repeated["body"])

        key = f"{package}:{version_str}"
        if key in STATE["releases"]:
            return self.fail(409, "already_released")

        release = Release(package, version, day)
        STATE["releases"][key] = release
        if package not in STATE["releases_by_package"]:
            STATE["releases_by_package"][package] = []
        STATE["releases_by_package"][package].append(release)
        STATE["releases_by_package"][package].sort(key=lambda r: r.version)
        STATE["highest_day"] = max(STATE["highest_day"], day)
        update_deployments_for_day(STATE["highest_day"])

        response = {"release": release.to_dict()}
        store_idempotency(caller, self.headers.get("Idempotency-Key", ""), "/releases", data, {"status": 201, "body": response})
        save_state()
        return self.send_json(201, response)

    def handle_advisories(self):
        caller_info = self.require_token(["feed"])
        if not caller_info:
            return
        caller, _ = caller_info

        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")

        required = ["advisory_id", "package", "ranges", "severity", "likelihood", "day"]
        if not all(k in data for k in required) or any(k not in required for k in data):
            return self.fail(422, "validation_failed")

        advisory_id = data["advisory_id"]
        package = data["package"]
        ranges_data = data["ranges"]
        severity = data["severity"]
        likelihood = data["likelihood"]
        day = data["day"]

        if not isinstance(advisory_id, str) or not validate_id(advisory_id):
            return self.fail(422, "validation_failed")
        if not isinstance(package, str) or not validate_package_name(package):
            return self.fail(422, "validation_failed")
        if not isinstance(ranges_data, list) or not (1 <= len(ranges_data) <= 10):
            return self.fail(422, "validation_failed")
        if not isinstance(severity, int) or not (0 <= severity <= 100):
            return self.fail(422, "validation_failed")
        if not isinstance(likelihood, int) or not (0 <= likelihood <= 1000):
            return self.fail(422, "validation_failed")
        if not isinstance(day, int) or day < 0:
            return self.fail(422, "validation_failed")

        ranges = []
        for r in ranges_data:
            if not isinstance(r, dict):
                return self.fail(422, "validation_failed")
            range_obj = Range.from_dict(r)
            if range_obj is None:
                return self.fail(422, "validation_failed")
            ranges.append(range_obj)

        if not self.check_stale_time(day):
            return

        repeated = self.check_idempotency_key(caller, "/advisories", data)
        if repeated is not None:
            return self.send_json(repeated["status"], repeated["body"])

        if advisory_id in STATE["advisories"]:
            return self.fail(409, "already_exists")

        advisory = Advisory(
            advisory_id=advisory_id,
            package=package,
            ranges=ranges,
            severity=severity,
            likelihood=likelihood,
            published_day=day,
        )
        STATE["advisories"][advisory_id] = advisory
        STATE["highest_day"] = max(STATE["highest_day"], day)
        update_deployments_for_day(STATE["highest_day"])

        update_all_exposures(day)

        response = {"advisory": advisory.to_dict()}
        store_idempotency(caller, self.headers.get("Idempotency-Key", ""), "/advisories", data, {"status": 201, "body": response})
        save_state()
        return self.send_json(201, response)

    def handle_advisory_exploited(self, advisory_id: str):
        caller_info = self.require_token(["feed"])
        if not caller_info:
            return
        caller, _ = caller_info

        if advisory_id not in STATE["advisories"]:
            return self.fail(404, "not_found")

        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")

        if "day" not in data or not isinstance(data["day"], int) or data["day"] < 0:
            return self.fail(422, "validation_failed")
        if any(k != "day" for k in data):
            return self.fail(422, "validation_failed")
        day = data["day"]

        if not self.check_stale_time(day):
            return

        repeated = self.check_idempotency_key(caller, f"/advisories/{advisory_id}/exploited", data)
        if repeated is not None:
            return self.send_json(repeated["status"], repeated["body"])

        advisory = STATE["advisories"][advisory_id]
        if advisory.exploited_day is not None:
            return self.fail(409, "already_exploited")

        advisory.exploited_day = day
        STATE["highest_day"] = max(STATE["highest_day"], day)
        update_deployments_for_day(STATE["highest_day"])

        update_all_exposures(day)

        response = {"advisory": advisory.to_dict()}
        store_idempotency(caller, self.headers.get("Idempotency-Key", ""), f"/advisories/{advisory_id}/exploited", data, {"status": 200, "body": response})
        save_state()
        return self.send_json(200, response)

    def handle_advisory_get(self, advisory_id: str):
        caller_info = self.require_token(["ops"])
        if not caller_info:
            return

        if advisory_id not in STATE["advisories"]:
            return self.fail(404, "not_found")

        advisory = STATE["advisories"][advisory_id]
        return self.send_json(200, {"advisory": advisory.to_dict()})

    def handle_scan(self, deployment_id: str):
        caller_info = self.require_token(["scanner"])
        if not caller_info:
            return
        caller, _ = caller_info

        if deployment_id not in STATE["deployments"]:
            return self.fail(404, "not_found")

        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")

        required = ["day", "packages"]
        if not all(k in data for k in required) or any(k not in required for k in data):
            return self.fail(422, "validation_failed")

        day = data["day"]
        packages_data = data["packages"]

        if not isinstance(day, int) or day < 0:
            return self.fail(422, "validation_failed")
        if not isinstance(packages_data, list):
            return self.fail(422, "validation_failed")

        seen_packages = set()
        packages = {}
        for p in packages_data:
            if not isinstance(p, dict) or "package" not in p or "version" not in p:
                return self.fail(422, "validation_failed")
            pkg = p["package"]
            ver_str = p["version"]
            if pkg in seen_packages:
                return self.fail(422, "validation_failed")
            seen_packages.add(pkg)
            if not isinstance(pkg, str) or not validate_package_name(pkg):
                return self.fail(422, "validation_failed")
            if not isinstance(ver_str, str):
                return self.fail(422, "validation_failed")
            version = Version.parse(ver_str)
            if version is None:
                return self.fail(422, "validation_failed")
            key = f"{pkg}:{ver_str}"
            if key not in STATE["releases"]:
                return self.fail(409, "unknown_release")
            packages[pkg] = version

        if not self.check_stale_time(day):
            return

        repeated = self.check_idempotency_key(caller, f"/deployments/{deployment_id}/scans", data)
        if repeated is not None:
            return self.send_json(repeated["status"], repeated["body"])

        deployment = STATE["deployments"][deployment_id]
        deployment.packages = packages
        deployment.last_scan_day = day
        STATE["highest_day"] = max(STATE["highest_day"], day)
        update_deployments_for_day(STATE["highest_day"])

        update_exposures_for_deployment(deployment, day)

        response = {"deployment": deployment.to_dict(day)}
        store_idempotency(caller, self.headers.get("Idempotency-Key", ""), f"/deployments/{deployment_id}/scans", data, {"status": 200, "body": response})
        save_state()
        return self.send_json(200, response)

    def handle_deployment_get(self, deployment_id: str):
        caller_info = self.require_token(["ops", "team"])
        if not caller_info:
            return
        caller, _ = caller_info

        if deployment_id not in STATE["deployments"]:
            return self.fail(404, "not_found")

        deployment = STATE["deployments"][deployment_id]
        if caller.startswith("team:") and caller.split(":")[1] != deployment.team_id:
            return self.fail(404, "not_found")

        return self.send_json(200, {"deployment": deployment.to_dict()})

    def handle_deployment_changes(self, deployment_id: str):
        caller_info = self.require_token(["ops"])
        if not caller_info:
            return
        caller, _ = caller_info

        if deployment_id not in STATE["deployments"]:
            return self.fail(404, "not_found")

        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")

        if "day" not in data or not isinstance(data["day"], int) or data["day"] < 0:
            return self.fail(422, "validation_failed")
        if not ("criticality" in data or "windows" in data):
            return self.fail(422, "validation_failed")
        if any(k not in ["day", "criticality", "windows"] for k in data):
            return self.fail(422, "validation_failed")

        day = data["day"]

        if "criticality" in data:
            crit = data["criticality"]
            if not isinstance(crit, int) or not (1 <= crit <= 5):
                return self.fail(422, "validation_failed")

        if "windows" in data:
            windows = data["windows"]
            if not isinstance(windows, list) or len(windows) == 0 or len(windows) != len(set(windows)):
                return self.fail(422, "validation_failed")
            if not all(isinstance(w, int) and 0 <= w <= 6 for w in windows):
                return self.fail(422, "validation_failed")

        if not self.check_stale_time(day):
            return

        repeated = self.check_idempotency_key(caller, f"/deployments/{deployment_id}/changes", data)
        if repeated is not None:
            return self.send_json(repeated["status"], repeated["body"])

        deployment = STATE["deployments"][deployment_id]

        if "criticality" in data:
            deployment.criticality = data["criticality"]
            deployment.criticality_history.append((day, deployment.criticality))

        if "windows" in data:
            deployment.windows = data["windows"]
            deployment.windows_history.append((day, deployment.windows.copy()))

        STATE["highest_day"] = max(STATE["highest_day"], day)
        update_deployments_for_day(STATE["highest_day"])

        response = {"deployment": deployment.to_dict(day)}
        store_idempotency(caller, self.headers.get("Idempotency-Key", ""), f"/deployments/{deployment_id}/changes", data, {"status": 200, "body": response})
        save_state()
        return self.send_json(200, response)

    def handle_exposures(self, query: dict):
        update_all_exposures(STATE["highest_day"])
        caller_info = self.require_token(["ops", "team"])
        if not caller_info:
            return
        caller, _ = caller_info

        deployment_id_filter = query.get("deployment_id", [None])[0]
        limit_str = query.get("limit", ["100"])[0]
        after_str = query.get("after", [None])[0]

        try:
            limit = int(limit_str)
        except ValueError:
            return self.fail(422, "validation_failed")
        if not (1 <= limit <= 500):
            return self.fail(422, "validation_failed")

        after = None
        if after_str:
            parts = after_str.split("/")
            if len(parts) != 2:
                return self.fail(422, "validation_failed")
            after = (parts[0], parts[1])

        if deployment_id_filter:
            if deployment_id_filter not in STATE["deployments"]:
                return self.fail(404, "not_found")
            if caller.startswith("team:") and caller.split(":")[1] != STATE["deployments"][deployment_id_filter].team_id:
                return self.fail(404, "not_found")

        all_exposures = []
        for dep_id, exposures in STATE["exposures"].items():
            if deployment_id_filter and dep_id != deployment_id_filter:
                continue
            if caller.startswith("team:") and STATE["deployments"][dep_id].team_id != caller.split(":")[1]:
                continue
            for exp in exposures.values():
                all_exposures.append(exp)

        all_exposures.sort(key=lambda e: e.sort_key())

        if after:
            filtered = []
            found = False
            for exp in all_exposures:
                if found:
                    filtered.append(exp)
                elif exp.sort_key() == after:
                    found = True
            all_exposures = filtered

        has_more = len(all_exposures) > limit
        result = [e.to_dict() for e in all_exposures[:limit]]

        return self.send_json(200, {"exposures": result, "has_more": has_more})

    def handle_plans(self):
        caller_info = self.require_token(["ops"])
        if not caller_info:
            return
        caller, _ = caller_info

        data = self.body()
        if data is None:
            return self.fail(422, "validation_failed")

        required = ["day", "slots"]
        if not all(k in data for k in required) or any(k not in required for k in data):
            return self.fail(422, "validation_failed")

        day = data["day"]
        slots = data["slots"]

        if not isinstance(day, int) or day < 0:
            return self.fail(422, "validation_failed")
        if not isinstance(slots, int) or not (0 <= slots <= 1000):
            return self.fail(422, "validation_failed")

        if not self.check_stale_time(day):
            return

        update_all_exposures(STATE["highest_day"])

        repeated = self.check_idempotency_key(caller, "/plans", data)
        if repeated is not None:
            return self.send_json(repeated["status"], repeated["body"])

        if day in STATE["plans"]:
            return self.fail(409, "already_planned")

        upgrades = []
        used_dep_pkg = set()

        # For each deployment/package, find the best upgrade version that closes the most total weight
        dep_pkg_options = {}  # (dep_id, pkg) -> list of (version, total_weight_closed, [advisory_ids])

        for dep_id, exposures in STATE["exposures"].items():
            deployment = STATE["deployments"][dep_id]
            if not deployment.is_in_window(day):
                continue

            # Group exposures by package
            pkg_exposures = {}
            for exp in exposures.values():
                advisory = STATE["advisories"][exp.advisory_id]
                if advisory.package not in pkg_exposures:
                    pkg_exposures[advisory.package] = []
                pkg_exposures[advisory.package].append((exp, advisory))

            for pkg, exp_adv_list in pkg_exposures.items():
                current_version = None
                # All exposures for this package should have the same current version
                for exp, _ in exp_adv_list:
                    current_version = exp.version
                    break

                pkg_releases = STATE["releases_by_package"].get(pkg, [])
                # Binary search for first release > current_version
                lo, hi = 0, len(pkg_releases)
                while lo < hi:
                    mid = (lo + hi) // 2
                    if pkg_releases[mid].version <= current_version:
                        lo = mid + 1
                    else:
                        hi = mid

                # For each candidate release version, compute total weight of exposures it would close
                version_options = []
                for r in pkg_releases[lo:]:
                    closed_weight = 0
                    closed_adv_ids = []
                    for exp, advisory in exp_adv_list:
                        if not advisory.contains_version(r.version):
                            weight = self.compute_weight(deployment, advisory, day)
                            closed_weight += weight
                            closed_adv_ids.append(advisory.advisory_id)
                    if closed_weight > 0:
                        version_options.append((r.version, closed_weight, closed_adv_ids))

                if version_options:
                    # Pick version that maximizes closed weight; tie-break by older version
                    version_options.sort(key=lambda x: (-x[1], x[0]))
                    best_version, best_weight, best_adv_ids = version_options[0]
                    dep_pkg_options[(dep_id, pkg)] = (best_version, best_weight, best_adv_ids)

        # Sort deployment/packages by best weight (highest first), then dep_id, then pkg
        sorted_options = sorted(
            dep_pkg_options.items(),
            key=lambda x: (-x[1][1], x[0][0], x[0][1])
        )

        for (dep_id, pkg), (version, weight, adv_ids) in sorted_options:
            if len(upgrades) >= slots:
                break
            upgrades.append({"deployment_id": dep_id, "package": pkg, "version": str(version)})

        plan = Plan(day, slots, upgrades)
        STATE["plans"][day] = plan
        STATE["highest_day"] = max(STATE["highest_day"], day)
        update_deployments_for_day(STATE["highest_day"])

        response = {"plan": plan.to_dict()}
        store_idempotency(caller, self.headers.get("Idempotency-Key", ""), "/plans", data, {"status": 201, "body": response})
        save_state()
        return self.send_json(201, response)

    def compute_weight(self, deployment: Deployment, advisory: Advisory, day: int) -> int:
        criticality = deployment.get_criticality_on_day(day)
        exploited = advisory.exploited_day is not None and advisory.exploited_day <= day
        fix_by = compute_fix_by(0, advisory.severity)
        for exp in STATE["exposures"].get(deployment.deployment_id, {}).values():
            if exp.advisory_id == advisory.advisory_id:
                fix_by = exp.fix_by
                break
        overdue = day > fix_by
        weight = criticality * advisory.severity
        if exploited:
            weight *= 10
        if overdue:
            weight *= 5
        return weight

    def handle_summary(self):
        update_all_exposures(STATE["highest_day"])
        caller_info = self.require_token(["ops"])
        if not caller_info:
            return

        day = STATE["highest_day"]
        open_exposures = 0
        overdue = 0
        exploited_open = 0
        risk = 0

        for dep_id, exposures in STATE["exposures"].items():
            deployment = STATE["deployments"][dep_id]
            for exp in exposures.values():
                open_exposures += 1
                if exp.overdue:
                    overdue += 1
                if exp.exploited:
                    exploited_open += 1
                advisory = STATE["advisories"][exp.advisory_id]
                risk += self.compute_weight(deployment, advisory, day)

        response = {
            "day": day,
            "open_exposures": open_exposures,
            "overdue": overdue,
            "exploited_open": exploited_open,
            "risk": risk,
        }
        return self.send_json(200, response)


class Server(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True


def main() -> None:
    load_state()
    port = int(os.environ.get("PORT", "8080"))
    print(f"exposure service listening on 0.0.0.0:{port}", flush=True)
    Server(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()