"""Exposure service - stage 1.

Tracks which software deployments run, which published advisories they are
exposed to, and which upgrades to make each day. Pure stdlib HTTP service so it
builds and runs with no outbound network at run time.
"""
from __future__ import annotations

import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
VERSION_RE = re.compile(r"^(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})$")

STATE_PATH = "/app/state.json"
SEP = "\x00"

state_lock = threading.Lock()


def new_state():
    return {
        "version": 1,
        "highest_day": 0,
        "teams": [],
        "deployments": [],
        "changes": {},
        "feed_token": None,
        "scanner_token": None,
        "ops_token": None,
        "tokens": {},
        "kinds": {},
        "releases": {},
        "advisories": {},
        "scans": {},
        "open_exposures": {},
        "plans": {},
        "idempotency": {},
        "all_tokens": [],
    }


state = new_state()


def load_state():
    global state
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r") as f:
                state = json.load(f)
        except Exception:
            state = new_state()
    else:
        state = new_state()


def save_state():
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, STATE_PATH)


# ---------- version / name helpers ----------
def parse_version(v):
    if not isinstance(v, str):
        return None
    m = VERSION_RE.match(v)
    if not m:
        return None
    return tuple(int(x) for x in v.split("."))


def version_str(t):
    return "%d.%d.%d" % (t[0], t[1], t[2])


def parse_range(r):
    intr = r.get("introduced")
    fixed = r.get("fixed")
    it = parse_version(intr) if intr is not None else None
    ft = parse_version(fixed) if fixed is not None else None
    return (it, ft)


def in_range(v, r):
    intr, fixed = r
    if intr is not None and v < intr:
        return False
    if fixed is not None and not (v < fixed):
        return False
    return True


def valid_package(name):
    return isinstance(name, str) and bool(PACKAGE_RE.match(name))


def valid_id(s):
    return isinstance(s, str) and bool(ID_RE.match(s))


# ---------- state accessors ----------
def find_deployment(dep_id):
    for d in state["deployments"]:
        if d["deployment_id"] == dep_id:
            return d
    return None


def deployment_runs(dep_id):
    scan = state["scans"].get(dep_id)
    if not scan:
        return {}
    return {p["package"]: p["version"] for p in scan["packages"]}


def effective(dep_id, day):
    dep = find_deployment(dep_id)
    crit = dep["criticality"]
    wins = list(dep["windows"])
    for ch in sorted(state["changes"].get(dep_id, []), key=lambda c: c["day"]):
        if ch["day"] <= day:
            if "criticality" in ch:
                crit = ch["criticality"]
            if "windows" in ch:
                wins = list(ch["windows"])
    return crit, wins


def compute_fix_by(severity, opened):
    if severity >= 90:
        return opened + 7
    if severity >= 70:
        return opened + 30
    if severity >= 40:
        return opened + 90
    return opened + 180


def refresh_exposures_for_deployment(dep_id, day):
    runs = deployment_runs(dep_id)
    candidates = {}
    for adv_id, adv in state["advisories"].items():
        pkg = adv["package"]
        if pkg in runs:
            v = parse_version(runs[pkg])
            if v is not None and any(in_range(v, parse_range(r)) for r in adv["ranges"]):
                candidates[adv_id] = pkg
    keys = [k for k in state["open_exposures"] if k.startswith(dep_id + SEP)]
    for k in keys:
        adv_id = k[len(dep_id) + 1:]
        if adv_id not in candidates:
            del state["open_exposures"][k]
    for adv_id, pkg in candidates.items():
        k = dep_id + SEP + adv_id
        v = parse_version(runs[pkg])
        adv = state["advisories"][adv_id]
        if k not in state["open_exposures"]:
            fix_by = compute_fix_by(adv["severity"], day)
            state["open_exposures"][k] = {
                "deployment_id": dep_id,
                "advisory_id": adv_id,
                "package": pkg,
                "version": version_str(v),
                "opened_day": day,
                "fix_by": fix_by,
            }
        else:
            state["open_exposures"][k]["version"] = version_str(v)


def refresh_exposures_for_advisory(adv_id, day):
    adv = state["advisories"][adv_id]
    pkg = adv["package"]
    for dep_id, scan in state["scans"].items():
        runs = {p["package"]: p["version"] for p in scan["packages"]}
        if pkg in runs:
            v = parse_version(runs[pkg])
            if v is not None and any(in_range(v, parse_range(r)) for r in adv["ranges"]):
                k = dep_id + SEP + adv_id
                if k not in state["open_exposures"]:
                    fix_by = compute_fix_by(adv["severity"], day)
                    state["open_exposures"][k] = {
                        "deployment_id": dep_id,
                        "advisory_id": adv_id,
                        "package": pkg,
                        "version": version_str(v),
                        "opened_day": day,
                        "fix_by": fix_by,
                    }


def exposure_weight(exp, adv, day, crit):
    w = crit * adv["severity"]
    ed = adv.get("exploited_day")
    if ed is not None and ed <= day:
        w *= 10
    if day > exp["fix_by"]:
        w *= 5
    return w


# ---------- validation helpers ----------
def require_fields(body, required, allowed):
    if not isinstance(body, dict):
        return "body must be an object"
    for f in required:
        if f not in body:
            return "missing field: %s" % f
    for f in body:
        if f not in allowed:
            return "unknown field: %s" % f
    return None


def require_int(value, lo, hi):
    if not isinstance(value, int) or isinstance(value, bool):
        return False
    return lo <= value <= hi


# ---------- HTTP handler ----------
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_json(self, status, payload):
        body = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(status)
        if body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def fail(self, status, code):
        self.send_json(status, {"error": {"code": code, "message": code}})

    def get_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        return self.rfile.read(length) if length else b""

    def parse_json(self, raw):
        if not raw:
            return None, raw
        try:
            return json.loads(raw), raw
        except ValueError:
            return None, raw

    def authenticate(self):
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return None, None
        token = auth[7:]
        caller = state["tokens"].get(token)
        if caller is None:
            return None, None
        return caller, state["kinds"].get(caller, "team")

    def may(self, caller, kind, endpoint):
        if caller == "ops":
            return True
        if kind == "feed" and endpoint in ("releases", "advisories", "advisories_exploited"):
            return True
        if kind == "scanner" and endpoint == "scans":
            return True
        if kind == "team" and endpoint in ("deployments_get", "exposures"):
            return True
        return False

    def caller_team(self, caller):
        if state["kinds"].get(caller) == "team":
            return caller
        return None

    def route(self, method):
        path = urlparse(self.path).path.rstrip("/") or "/"

        if method == "GET" and path == "/health":
            self.send_json(200, None)
            return

        if path.startswith("/_test/"):
            self._test_route(method, path)
            return

        with state_lock:
            self._authed_route(method, path)

    def _test_route(self, method, path):
        if method == "POST" and path == "/_test/reset":
            self.reset()
        elif method == "GET" and path == "/_test/export":
            self.export_()
        elif method == "POST" and path == "/_test/import":
            self.import_()
        else:
            self.fail(404, "not_found")

    def _authed_route(self, method, path):
        caller, kind = self.authenticate()
        if caller is None:
            self.fail(401, "unauthenticated")
            return

        # ---- tokens ----
        if method == "POST" and path == "/tokens":
            if not self.may(caller, kind, "tokens"):
                self.fail(403, "forbidden")
                return
            self.tokens_endpoint(caller)
            return

        # ---- releases ----
        if method == "POST" and path == "/releases":
            if not self.may(caller, kind, "releases"):
                self.fail(403, "forbidden")
                return
            self.releases_endpoint(caller)
            return

        # ---- advisories ----
        if method == "POST" and path == "/advisories":
            if not self.may(caller, kind, "advisories"):
                self.fail(403, "forbidden")
                return
            self.advisories_endpoint(caller)
            return

        m = re.match(r"^/advisories/([^/]+)/exploited$", path)
        if m and method == "POST":
            if not self.may(caller, kind, "advisories_exploited"):
                self.fail(403, "forbidden")
                return
            self.advisories_exploited_endpoint(caller, m.group(1))
            return

        m = re.match(r"^/advisories/([^/]+)$", path)
        if m and method == "GET":
            if not self.may(caller, kind, "advisories"):
                self.fail(403, "forbidden")
                return
            self.advisories_get_endpoint(m.group(1))
            return

        # ---- deployments scans ----
        m = re.match(r"^/deployments/([^/]+)/scans$", path)
        if m and method == "POST":
            if not self.may(caller, kind, "scans"):
                self.fail(403, "forbidden")
                return
            self.scans_endpoint(caller, m.group(1))
            return

        # ---- deployments get ----
        m = re.match(r"^/deployments/([^/]+)$", path)
        if m and method == "GET":
            if not self.may(caller, kind, "deployments_get"):
                self.fail(403, "forbidden")
                return
            self.deployments_get_endpoint(caller, m.group(1))
            return

        # ---- deployments changes ----
        m = re.match(r"^/deployments/([^/]+)/changes$", path)
        if m and method == "POST":
            if not self.may(caller, kind, "tokens"):
                self.fail(403, "forbidden")
                return
            self.changes_endpoint(caller, m.group(1))
            return

        # ---- plans ----
        if method == "POST" and path == "/plans":
            if not self.may(caller, kind, "tokens"):
                self.fail(403, "forbidden")
                return
            self.plans_endpoint(caller)
            return

        # ---- exposures ----
        if method == "GET" and path == "/exposures":
            if not self.may(caller, kind, "exposures"):
                self.fail(403, "forbidden")
                return
            self.exposures_endpoint(caller)
            return

        # ---- summary ----
        if method == "GET" and path == "/summary":
            if not self.may(caller, kind, "summary"):
                self.fail(403, "forbidden")
                return
            self.summary_endpoint()
            return

        self.fail(404, "not_found")

    # ---------- idempotency ----------
    def idem_check(self, caller, key, path, body_raw):
        """Returns ('cached', status, body) or ('reuse',) or None."""
        by_key = state["idempotency"].setdefault(caller, {})
        entry = by_key.get(key)
        if entry is not None:
            if entry["path"] == path and entry["body"] == body_raw.decode("latin-1"):
                return ("cached", entry["status"], entry["response"])
            return ("reuse",)
        return None

    def idem_store(self, caller, key, path, body_raw, status, response):
        state["idempotency"].setdefault(caller, {})[key] = {
            "path": path,
            "body": body_raw.decode("latin-1"),
            "status": status,
            "response": response,
        }

    def idem_respond(self, caller, key, path, raw):
        """Returns (status, response) to send immediately, or None to proceed."""
        res = self.idem_check(caller, key, path, raw)
        if res is None:
            return None
        if res == ("reuse",):
            return (409, {"error": {"code": "idempotency_key_reuse", "message": "idempotency_key_reuse"}})
        _, status, response = res
        return (status, response)

    # ---------- reset ----------
    def reset(self):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        err = require_fields(body, ["teams", "deployments", "feed_token", "scanner_token", "ops_token"],
                             ["teams", "deployments", "feed_token", "scanner_token", "ops_token"])
        if err:
            self.fail(422, "validation_failed")
            return
        if not isinstance(body["teams"], list) or not isinstance(body["deployments"], list):
            self.fail(422, "validation_failed")
            return
        ft = body["feed_token"]; st = body["scanner_token"]; ot = body["ops_token"]
        for t in (ft, st, ot):
            if not isinstance(t, str) or not t:
                self.fail(422, "validation_failed")
                return
        team_ids = []
        team_tokens = []
        for t in body["teams"]:
            if not isinstance(t, dict) or set(t.keys()) != {"team_id", "token"}:
                self.fail(422, "validation_failed")
                return
            if not valid_id(t["team_id"]) or not isinstance(t["token"], str) or not t["token"]:
                self.fail(422, "validation_failed")
                return
            team_ids.append(t["team_id"])
            team_tokens.append(t["token"])
        if len(set(team_ids)) != len(team_ids):
            self.fail(422, "validation_failed")
            return
        dep_ids = []
        for d in body["deployments"]:
            if not isinstance(d, dict) or set(d.keys()) != {"deployment_id", "team_id", "criticality", "windows"}:
                self.fail(422, "validation_failed")
                return
            if not valid_id(d["deployment_id"]):
                self.fail(422, "validation_failed")
                return
            if d["team_id"] not in team_ids:
                self.fail(422, "validation_failed")
                return
            if not require_int(d["criticality"], 1, 5):
                self.fail(422, "validation_failed")
                return
            wins = d["windows"]
            if not isinstance(wins, list) or not wins:
                self.fail(422, "validation_failed")
                return
            if any(not isinstance(w, int) or isinstance(w, bool) or w < 0 or w > 6 for w in wins):
                self.fail(422, "validation_failed")
                return
            if len(set(wins)) != len(wins):
                self.fail(422, "validation_failed")
                return
            dep_ids.append(d["deployment_id"])
        if len(set(dep_ids)) != len(dep_ids):
            self.fail(422, "validation_failed")
            return
        all_tokens = team_tokens + [ft, st, ot]
        if len(set(all_tokens)) != len(all_tokens):
            self.fail(422, "validation_failed")
            return
        # valid -> replace
        state.clear()
        state.update({
            "version": 1,
            "highest_day": 0,
            "teams": [{"team_id": t["team_id"], "token": t["token"]} for t in body["teams"]],
            "deployments": [{"deployment_id": d["deployment_id"], "team_id": d["team_id"],
                             "criticality": d["criticality"], "windows": list(d["windows"])}
                            for d in body["deployments"]],
            "changes": {},
            "feed_token": ft, "scanner_token": st, "ops_token": ot,
            "tokens": {t["token"]: t["team_id"] for t in body["teams"]}
            | {ft: "feed", st: "scanner", ot: "ops"},
            "kinds": {t["team_id"]: "team" for t in body["teams"]}
            | {"feed": "feed", "scanner": "scanner", "ops": "ops"},
            "releases": {}, "advisories": {}, "scans": {}, "open_exposures": {},
            "plans": {}, "idempotency": {}, "all_tokens": list(all_tokens),
        })
        save_state()
        self.send_json(204, None)

    # ---------- export / import ----------
    def export_(self):
        self.send_json(200, state)

    def import_(self):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict) or body.get("version") != 1:
            self.fail(422, "validation_failed")
            return
        required = {"version", "highest_day", "teams", "deployments", "changes",
                    "feed_token", "scanner_token", "ops_token", "tokens", "kinds",
                    "releases", "advisories", "scans", "open_exposures", "plans",
                    "idempotency", "all_tokens"}
        if not required.issubset(body.keys()):
            self.fail(422, "validation_failed")
            return
        state.clear()
        state.update(body)
        save_state()
        self.send_json(204, None)

    # ---------- tokens ----------
    def tokens_endpoint(self, caller):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["token", "day"], ["token", "day", "team_id", "feed", "scanner", "role"])
        if err:
            self.fail(422, "validation_failed")
            return
        token = body["token"]
        day = body["day"]
        if not isinstance(token, str) or not token:
            self.fail(422, "validation_failed")
            return
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        # key header
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        # exactly one recipient indicator
        indicators = [k for k in ("team_id", "feed", "scanner", "role") if k in body]
        if len(indicators) != 1:
            self.fail(422, "validation_failed")
            return
        if token in state["all_tokens"]:
            self.fail(409, "token_taken")
            return
        # recipient
        recipient = None  # (kind, caller_id)
        rid = indicators[0]
        if rid == "team_id":
            team_id = body["team_id"]
            if not valid_id(team_id) or team_id not in {t["team_id"] for t in state["teams"]}:
                self.fail(404, "not_found")
                return
            recipient = ("team", team_id)
        elif rid == "feed":
            recipient = ("feed", "feed")
        elif rid == "scanner":
            recipient = ("scanner", "scanner")
        elif rid == "role":
            role = body["role"]
            if role not in ("feed", "scanner"):
                self.fail(422, "validation_failed")
                return
            recipient = (role, role)
        # idempotency (path = /tokens)
        path = "/tokens"
        early = self.idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        # stale_time
        if day < state["highest_day"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            save_state()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        # apply
        kind, cid = recipient
        # remove old token for this caller
        old_tok = None
        for tok, c in list(state["tokens"].items()):
            if c == cid:
                old_tok = tok
                break
        if old_tok is not None:
            del state["tokens"][old_tok]
        state["tokens"][token] = cid
        state["kinds"][cid] = kind
        state["all_tokens"].append(token)
        if day > state["highest_day"]:
            state["highest_day"] = day
        self.idem_store(caller, key, path, raw, 200, {"token": {"team_id": cid, "day": day}})
        save_state()
        self.send_json(200, {"token": {"team_id": cid, "day": day}})

    # ---------- releases ----------
    def releases_endpoint(self, caller):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["package", "version", "day"], ["package", "version", "day"])
        if err:
            self.fail(422, "validation_failed")
            return
        package = body["package"]; version = body["version"]; day = body["day"]
        if not valid_package(package):
            self.fail(422, "validation_failed")
            return
        if parse_version(version) is None:
            self.fail(422, "validation_failed")
            return
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/releases"
        early = self.idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            save_state()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        pkg_rel = state["releases"].setdefault(package, {})
        if version in pkg_rel:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "already_released", "message": "already_released"}})
            save_state()
            self.send_json(409, {"error": {"code": "already_released", "message": "already_released"}})
            return
        pkg_rel[version] = day
        if day > state["highest_day"]:
            state["highest_day"] = day
        self.idem_store(caller, key, path, raw, 201, {"release": {"package": package, "version": version, "day": day}})
        save_state()
        self.send_json(201, {"release": {"package": package, "version": version, "day": day}})

    # ---------- advisories ----------
    def advisories_endpoint(self, caller):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["advisory_id", "package", "ranges", "severity", "likelihood", "day"],
                             ["advisory_id", "package", "ranges", "severity", "likelihood", "day"])
        if err:
            self.fail(422, "validation_failed")
            return
        advisory_id = body["advisory_id"]; package = body["package"]
        ranges = body["ranges"]; severity = body["severity"]; likelihood = body["likelihood"]; day = body["day"]
        if not valid_id(advisory_id):
            self.fail(422, "validation_failed")
            return
        if not valid_package(package):
            self.fail(422, "validation_failed")
            return
        if not isinstance(ranges, list) or not (1 <= len(ranges) <= 10):
            self.fail(422, "validation_failed")
            return
        parsed_ranges = []
        for r in ranges:
            if not isinstance(r, dict) or set(r.keys()) != {"introduced", "fixed"}:
                self.fail(422, "validation_failed")
                return
            pr = parse_range(r)
            parsed_ranges.append(pr)
            if pr[0] is not None and pr[1] is not None and not (pr[0] < pr[1]):
                self.fail(422, "validation_failed")
                return
        if not require_int(severity, 0, 100):
            self.fail(422, "validation_failed")
            return
        if not require_int(likelihood, 0, 1000):
            self.fail(422, "validation_failed")
            return
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/advisories"
        early = self.idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            save_state()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        if advisory_id in state["advisories"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "already_exists", "message": "already_exists"}})
            save_state()
            self.send_json(409, {"error": {"code": "already_exists", "message": "already_exists"}})
            return
        state["advisories"][advisory_id] = {
            "advisory_id": advisory_id, "package": package,
            "ranges": [{"introduced": r[0] and version_str(r[0]) or None, "fixed": r[1] and version_str(r[1]) or None}
                       for r in parsed_ranges],
            "severity": severity, "likelihood": likelihood,
            "published_day": day, "exploited_day": None,
        }
        # open exposures for deployments already running vulnerable version
        refresh_exposures_for_advisory(advisory_id, day)
        if day > state["highest_day"]:
            state["highest_day"] = day
        adv = state["advisories"][advisory_id]
        self.idem_store(caller, key, path, raw, 201, {"advisory": adv})
        save_state()
        self.send_json(201, {"advisory": adv})

    def advisories_exploited_endpoint(self, caller, advisory_id):
        if advisory_id not in state["advisories"]:
            self.fail(404, "not_found")
            return
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["day"], ["day"])
        if err:
            self.fail(422, "validation_failed")
            return
        day = body["day"]
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/advisories/%s/exploited" % advisory_id
        early = self.idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            save_state()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        adv = state["advisories"][advisory_id]
        if adv["exploited_day"] is not None:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "already_exploited", "message": "already_exploited"}})
            save_state()
            self.send_json(409, {"error": {"code": "already_exploited", "message": "already_exploited"}})
            return
        adv["exploited_day"] = day
        if day > state["highest_day"]:
            state["highest_day"] = day
        self.idem_store(caller, key, path, raw, 200, {"advisory": adv})
        save_state()
        self.send_json(200, {"advisory": adv})

    def advisories_get_endpoint(self, advisory_id):
        if advisory_id not in state["advisories"]:
            self.fail(404, "not_found")
            return
        self.send_json(200, {"advisory": state["advisories"][advisory_id]})

    # ---------- scans ----------
    def scans_endpoint(self, caller, dep_id):
        if find_deployment(dep_id) is None:
            self.fail(404, "not_found")
            return
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["day", "packages"], ["day", "packages"])
        if err:
            self.fail(422, "validation_failed")
            return
        day = body["day"]; packages = body["packages"]
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        if not isinstance(packages, list):
            self.fail(422, "validation_failed")
            return
        seen = set()
        parsed = []
        for p in packages:
            if not isinstance(p, dict) or set(p.keys()) != {"package", "version"}:
                self.fail(422, "validation_failed")
                return
            pkg = p["package"]; ver = p["version"]
            if not valid_package(pkg):
                self.fail(422, "validation_failed")
                return
            if pkg in seen:
                self.fail(422, "validation_failed")
                return
            seen.add(pkg)
            v = parse_version(ver)
            if v is None:
                self.fail(422, "validation_failed")
                return
            # released?
            pkg_rel = state["releases"].get(pkg, {})
            if ver not in pkg_rel:
                self.fail(409, "unknown_release")
                return
            parsed.append({"package": pkg, "version": ver})
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/deployments/%s/scans" % dep_id
        early = self.idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            save_state()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        state["scans"][dep_id] = {"packages": parsed, "last_scan_day": day}
        refresh_exposures_for_deployment(dep_id, day)
        if day > state["highest_day"]:
            state["highest_day"] = day
        self.idem_store(caller, key, path, raw, 200, {"deployment": serialize_deployment(dep_id)})
        save_state()
        self.send_json(200, {"deployment": serialize_deployment(dep_id)})

    # ---------- deployments get ----------
    def deployments_get_endpoint(self, caller, dep_id):
        dep = find_deployment(dep_id)
        if dep is None:
            self.fail(404, "not_found")
            return
        ct = self.caller_team(caller)
        if ct is not None and dep["team_id"] != ct:
            self.fail(404, "not_found")
            return
        self.send_json(200, {"deployment": serialize_deployment(dep_id)})

    # ---------- changes ----------
    def changes_endpoint(self, caller, dep_id):
        dep = find_deployment(dep_id)
        if dep is None:
            self.fail(404, "not_found")
            return
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["day"], ["day", "criticality", "windows"])
        if err:
            self.fail(422, "validation_failed")
            return
        day = body["day"]
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        has = False
        if "criticality" in body:
            if not require_int(body["criticality"], 1, 5):
                self.fail(422, "validation_failed")
                return
            has = True
        if "windows" in body:
            wins = body["windows"]
            if not isinstance(wins, list) or not wins:
                self.fail(422, "validation_failed")
                return
            if any(not isinstance(w, int) or isinstance(w, bool) or w < 0 or w > 6 for w in wins):
                self.fail(422, "validation_failed")
                return
            if len(set(wins)) != len(wins):
                self.fail(422, "validation_failed")
                return
            has = True
        if not has:
            self.fail(422, "validation_failed")
            return
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/deployments/%s/changes" % dep_id
        early = self.idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            save_state()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        ch = {"day": day}
        if "criticality" in body:
            ch["criticality"] = body["criticality"]
        if "windows" in body:
            ch["windows"] = list(body["windows"])
        state["changes"].setdefault(dep_id, []).append(ch)
        if day > state["highest_day"]:
            state["highest_day"] = day
        self.idem_store(caller, key, path, raw, 200, {"deployment": serialize_deployment(dep_id)})
        save_state()
        self.send_json(200, {"deployment": serialize_deployment(dep_id)})

    # ---------- plans ----------
    def plans_endpoint(self, caller):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["day", "slots"], ["day", "slots"])
        if err:
            self.fail(422, "validation_failed")
            return
        day = body["day"]; slots = body["slots"]
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        if not require_int(slots, 0, 1000):
            self.fail(422, "validation_failed")
            return
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/plans"
        early = self.idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            save_state()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        dkey = str(day)
        if dkey in state["plans"]:
            self.idem_store(caller, key, path, raw, 409, {"error": {"code": "already_planned", "message": "already_planned"}})
            save_state()
            self.send_json(409, {"error": {"code": "already_planned", "message": "already_planned"}})
            return
        upgrades = self.compute_plan(day, slots)
        state["plans"][dkey] = {"day": day, "slots": slots, "upgrades": upgrades}
        if day > state["highest_day"]:
            state["highest_day"] = day
        self.idem_store(caller, key, path, raw, 201, {"plan": {"day": day, "slots": slots, "upgrades": upgrades}})
        save_state()
        self.send_json(201, {"plan": {"day": day, "slots": slots, "upgrades": upgrades}})

    def compute_plan(self, day, slots):
        by_dep_pkg = {}
        for key, exp in state["open_exposures"].items():
            dep_id, adv_id = key.split(SEP, 1)
            dep = find_deployment(dep_id)
            if dep is None:
                continue
            crit, wins = effective(dep_id, day)
            if (day % 7) not in wins:
                continue
            adv = state["advisories"].get(adv_id)
            if adv is None:
                continue
            pkg = adv["package"]
            runs = deployment_runs(dep_id)
            if pkg not in runs:
                continue
            run_v = parse_version(runs[pkg])
            if run_v is None:
                continue
            by_dep_pkg.setdefault((dep_id, pkg), []).append((key, adv, run_v, exp))

        cand_list = []
        for (dep_id, pkg), items in by_dep_pkg.items():
            run_v = items[0][2]
            pkg_releases = state["releases"].get(pkg, {})
            for w_str in pkg_releases:
                W = parse_version(w_str)
                if W is None or not (W > run_v):
                    continue
                closed = []
                for (key, adv, rv, exp) in items:
                    if any(in_range(W, parse_range(r)) for r in adv["ranges"]):
                        continue
                    closed.append(key)
                if closed:
                    cand_list.append((dep_id, pkg, w_str, closed))

        weights = {}
        for (dep_id, pkg), items in by_dep_pkg.items():
            crit, _ = effective(dep_id, day)
            for (key, adv, rv, exp) in items:
                weights[key] = exposure_weight(exp, adv, day, crit)

        remaining = set()
        for items in by_dep_pkg.values():
            for (k, _, _, _) in items:
                remaining.add(k)

        used = set()
        upgrades = []
        for _ in range(slots):
            best = None
            best_weight = -1
            best_key = None
            for (dep_id, pkg, w_str, closed) in cand_list:
                if (dep_id, pkg) in used:
                    continue
                eff = [k for k in closed if k in remaining]
                if not eff:
                    continue
                wsum = sum(weights.get(k, 0) for k in eff)
                k = (dep_id, pkg, w_str)
                if best is None or wsum > best_weight or (wsum == best_weight and k < best_key):
                    best_weight = wsum
                    best = (dep_id, pkg, w_str, eff)
                    best_key = k
            if best is None:
                break
            dep_id, pkg, w_str, eff = best
            used.add((dep_id, pkg))
            remaining -= set(eff)
            upgrades.append({"deployment_id": dep_id, "package": pkg, "version": w_str})
        return upgrades

    # ---------- exposures ----------
    def exposures_endpoint(self, caller):
        qs = parse_qs(urlparse(self.path).query)
        ct = self.caller_team(caller)
        dep_param = qs.get("deployment_id", [None])[0]
        limit_s = qs.get("limit", ["100"])[0]
        after = qs.get("after", [None])[0]
        # limit
        try:
            limit = int(limit_s)
        except ValueError:
            self.fail(422, "validation_failed")
            return
        if not (1 <= limit <= 500):
            self.fail(422, "validation_failed")
            return
        # after
        after_key = None
        if after is not None:
            parts = after.split("/")
            if len(parts) != 2 or not parts[0] or not parts[1]:
                self.fail(422, "validation_failed")
                return
            after_key = parts[0] + SEP + parts[1]
        # deployment filter
        if dep_param is not None:
            dep = find_deployment(dep_param)
            if dep is None:
                self.fail(404, "not_found")
                return
            if ct is not None and dep["team_id"] != ct:
                self.fail(404, "not_found")
                return
            filter_dep = dep_param
        else:
            filter_dep = None
        # collect
        exposures = []
        for key, exp in state["open_exposures"].items():
            dep_id = key.split(SEP, 1)[0]
            if filter_dep is not None and dep_id != filter_dep:
                continue
            if ct is not None:
                dep = find_deployment(dep_id)
                if dep is None or dep["team_id"] != ct:
                    continue
            exposures.append(exp)
        exposures.sort(key=lambda e: (e["deployment_id"], e["advisory_id"]))
        # after
        if after_key is not None:
            exposures = [e for e in exposures if (e["deployment_id"] + SEP + e["advisory_id"]) > after_key]
        page = exposures[:limit]
        has_more = len(exposures) > limit
        result = []
        for e in page:
            adv = state["advisories"].get(e["advisory_id"])
            exploited = adv is not None and adv.get("exploited_day") is not None
            overdue = state["highest_day"] > e["fix_by"]
            result.append({
                "deployment_id": e["deployment_id"],
                "advisory_id": e["advisory_id"],
                "package": e["package"],
                "version": e["version"],
                "opened_day": e["opened_day"],
                "fix_by": e["fix_by"],
                "exploited": exploited,
                "overdue": overdue,
            })
        self.send_json(200, {"exposures": result, "has_more": has_more})

    # ---------- summary ----------
    def summary_endpoint(self):
        day = state["highest_day"]
        open_exps = list(state["open_exposures"].values())
        open_count = len(open_exps)
        overdue = 0
        exploited_open = 0
        risk = 0
        for exp in open_exps:
            adv = state["advisories"].get(exp["advisory_id"])
            if adv is None:
                continue
            dep = find_deployment(exp["deployment_id"])
            crit = dep["criticality"] if dep else 1
            crit, _ = effective(exp["deployment_id"], day)
            w = exposure_weight(exp, adv, day, crit)
            risk += w
            if day > exp["fix_by"]:
                overdue += 1
            if adv.get("exploited_day") is not None:
                exploited_open += 1
        self.send_json(200, {
            "day": day, "open_exposures": open_count, "overdue": overdue,
            "exploited_open": exploited_open, "risk": risk,
        })

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")


def serialize_deployment(dep_id):
    dep = find_deployment(dep_id)
    crit, wins = effective(dep_id, state["highest_day"])
    scan = state["scans"].get(dep_id)
    packages = []
    if scan:
        packages = sorted([(p["package"], p["version"]) for p in scan["packages"]])
    return {
        "deployment_id": dep_id,
        "team_id": dep["team_id"],
        "criticality": crit,
        "windows": list(wins),
        "packages": [{"package": p, "version": v} for p, v in packages],
        "last_scan_day": scan["last_scan_day"] if scan else None,
    }


class Server(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True


def main():
    load_state()
    port = int(os.environ.get("PORT", "8080"))
    print("exposure listening on 0.0.0.0:%d" % port, flush=True)
    Server(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
