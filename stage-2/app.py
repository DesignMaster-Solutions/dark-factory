"""Exposure service - stage 2.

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

ECOSYSTEMS = ("plain", "wren", "heron", "crane")
ECOSYSTEM_SET = set(ECOSYSTEMS)
DEFAULT_ECOSYSTEM = "plain"
SEP = "\x00"
MAX_VERSION_LEN = 64

STATE_PATH = "/app/state.json"
STATE_VERSION = 2

NUM_RE = re.compile(r"^(0|[1-9][0-9]{0,8})$")
PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


def is_valid_number(s):
    return isinstance(s, str) and bool(NUM_RE.match(s))


def valid_package(name):
    return isinstance(name, str) and bool(PACKAGE_RE.match(name))


def valid_id(s):
    return isinstance(s, str) and bool(ID_RE.match(s))


# =====================================================================
# Version parsing / comparison per ecosystem
# Keys are tuples that compare correctly with Python's tuple ordering.
# =====================================================================

def parse_plain(text):
    m = re.match(r"^(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})$", text)
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def parse_wren(text):
    m = re.match(
        r"^(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})"
        r"(-[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*)?"
        r"(\+[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*)?$",
        text,
    )
    if not m:
        return None
    major = int(m.group(1)); minor = int(m.group(2)); patch = int(m.group(3))
    pre = m.group(4)
    if pre is None:
        pre_flag = 1          # no pre-release is newer
        pre_tuple = ()
    else:
        pre_flag = 0
        ids = pre[1:].split(".")
        out = []
        for ident in ids:
            if ident.isdigit():
                if not is_valid_number(ident):
                    return None
                out.append((1, int(ident)))     # numeric is newer
            else:
                out.append((0, ident))           # alphanumeric
        pre_tuple = tuple(out)
    return (major, minor, patch, pre_flag, pre_tuple)


def parse_heron(text):
    epoch = 0
    m = re.match(r"^(0|[1-9][0-9]{0,8})!", text)
    if m:
        epoch = int(m.group(1))
        text = text[m.end():]
    m = re.match(r"^((0|[1-9][0-9]{0,8})(\.(0|[1-9][0-9]{0,8})){0,4})", text)
    if not m:
        return None
    release_str = m.group(1)
    release = tuple(int(x) for x in release_str.split("."))
    text = text[m.end():]
    suffix_rank = 4   # no suffix
    suffix_num = 0
    if text:
        m = re.match(r"^(a|b|rc)(0|[1-9][0-9]{0,8})$", text)
        if m:
            suffix_rank = {"a": 1, "b": 2, "rc": 3}[m.group(1)]
            suffix_num = int(m.group(2))
        else:
            m = re.match(r"^\.post(0|[1-9][0-9]{0,8})$", text)
            if m:
                suffix_rank = 5
                suffix_num = int(m.group(1))
            else:
                m = re.match(r"^\.dev(0|[1-9][0-9]{0,8})$", text)
                if m:
                    suffix_rank = 0
                    suffix_num = int(m.group(1))
                else:
                    return None
    rel_padded = release + (0,) * (5 - len(release))
    return (epoch,) + rel_padded + (suffix_rank, suffix_num)


def char_key(c):
    if c == "~":
        return (0, "")
    if c == ".":
        return (3, "")
    if c == "+":
        return (4, "")
    return (2, c)


def crane_part_key(part):
    runs = []
    i = 0
    n = len(part)
    while i < n:
        j = i
        while j < n and part[j].isdigit():
            j += 1
        num_str = part[i:j]
        if len(num_str) > 9:
            return None
        runs.append((1, int(num_str)))
        i = j
        j = i
        while j < n and not part[j].isdigit():
            j += 1
        runs.append((0, tuple(char_key(c) for c in part[i:j]) + ((1, ""),)))
        i = j
    return tuple(runs)


def parse_crane(text):
    epoch = 0
    m = re.match(r"^(0|[1-9][0-9]{0,8}):", text)
    if m:
        epoch = int(m.group(1))
        text = text[m.end():]
    m = re.match(r"^[0-9][0-9A-Za-z.+~]*", text)
    if not m:
        return None
    upstream = m.group(0)
    text = text[m.end():]
    revision = crane_part_key("0")
    if text:
        if not text.startswith("-"):
            return None
        rev_text = text[1:]
        if not rev_text or not re.match(r"^[0-9A-Za-z.+~]+$", rev_text):
            return None
        rk = crane_part_key(rev_text)
        if rk is None:
            return None
        revision = rk
        text = ""
    if text:
        return None
    uk = crane_part_key(upstream)
    if uk is None:
        return None
    return (epoch, uk, revision)


def parse_version(ecosystem, text):
    if not isinstance(text, str) or len(text) > MAX_VERSION_LEN:
        return None
    if ecosystem == "plain":
        return parse_plain(text)
    if ecosystem == "wren":
        return parse_wren(text)
    if ecosystem == "heron":
        return parse_heron(text)
    if ecosystem == "crane":
        return parse_crane(text)
    return None


def valid_ecosystem(e):
    return e in ECOSYSTEM_SET


def in_range(v, r):
    intro, fixed = r
    if intro is not None and v < intro:
        return False
    if fixed is not None and not (v < fixed):
        return False
    return True


# =====================================================================
# State
# =====================================================================

def new_state():
    return {
        "version": STATE_VERSION,
        "highest_day": 0,
        "teams": [],
        "deployments": [],
        "changes": {},
        "feed_token": None,
        "scanner_token": None,
        "ops_token": None,
        "tokens": {},
        "kinds": {},
        "releases": {e: {} for e in ECOSYSTEMS},
        "yanks": {},
        "advisories": {},
        "scans": {},
        "open_exposures": {},
        "plans": {},
        "all_tokens": [],
        "freezes": {},
    }


state = new_state()
idempotency = {}
_idem_written = set()
state_lock = threading.Lock()


def load_state():
    global state, idempotency, _idem_written
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r") as f:
                state = decode_state(json.load(f))
        except Exception:
            state = new_state()
    else:
        state = new_state()
    idem_path = STATE_PATH + ".idem"
    idempotency = {}
    _idem_written = set()
    if os.path.exists(idem_path):
        try:
            with open(idem_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    entry = json.loads(line)
                    caller = entry["caller"]
                    key = entry["key"]
                    idempotency.setdefault(caller, {})[key] = {
                        "path": entry["path"],
                        "body": entry["body"],
                        "status": entry["status"],
                        "response": entry["response"],
                    }
                    _idem_written.add((caller, key))
        except Exception:
            idempotency = {}
            _idem_written = set()


def _do_persist():
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(encode_state(state), f)
    os.replace(tmp, STATE_PATH)


_idem_file = None


def _idem_path():
    return STATE_PATH + ".idem"


def _append_idem(caller, key, path, body, status, response):
    global _idem_file
    if (caller, key) in _idem_written:
        return
    _idem_written.add((caller, key))
    if _idem_file is None:
        _idem_file = open(_idem_path(), "a")
    record = json.dumps({
        "caller": caller, "key": key, "path": path,
        "body": body, "status": status, "response": response,
    })
    _idem_file.write(record + "\n")
    _idem_file.flush()


def persist():
    _do_persist()


def _reset_idem_file():
    global _idem_written, _idem_file
    if _idem_file is not None:
        _idem_file.close()
        _idem_file = None
    try:
        os.remove(_idem_path())
    except OSError:
        pass
    _idem_written = set()


def encode_vkey(vkey):
    return json.dumps(vkey)


def decode_vkey(s):
    def conv(o):
        if isinstance(o, list):
            return tuple(conv(x) for x in o)
        return o
    return conv(json.loads(s))


def encode_state(s):
    rel = {}
    for e, pkgs in s["releases"].items():
        rel[e] = {}
        for pkg, vers in pkgs.items():
            rel[e][pkg] = {encode_vkey(vk): info for vk, info in vers.items()}
    yanks = {}
    for (e, pkg, vk), day in s["yanks"].items():
        yanks[json.dumps([e, pkg, encode_vkey(vk)])] = day
    advs = {}
    for aid, adv in s["advisories"].items():
        a = dict(adv)
        a["range_keys"] = [
            [(encode_vkey(it) if it is not None else None),
             (encode_vkey(ft) if ft is not None else None)]
            for (it, ft) in adv["range_keys"]
        ]
        advs[aid] = a
    scans = {}
    for dep, scan in s["scans"].items():
        sc = {"packages": [], "last_scan_day": scan["last_scan_day"]}
        for p in scan["packages"]:
            sc["packages"].append({
                "ecosystem": p["ecosystem"], "package": p["package"],
                "version": p["version"], "vkey": encode_vkey(p["vkey"]),
            })
        scans[dep] = sc
    return {
        "version": s["version"], "highest_day": s["highest_day"],
        "teams": s["teams"], "deployments": s["deployments"],
        "changes": s["changes"],
        "feed_token": s["feed_token"], "scanner_token": s["scanner_token"],
        "ops_token": s["ops_token"], "tokens": s["tokens"], "kinds": s["kinds"],
        "releases": rel, "yanks": yanks, "advisories": advs,
        "scans": scans, "open_exposures": s["open_exposures"],
        "plans": s["plans"],
        "all_tokens": s["all_tokens"], "freezes": s["freezes"],
    }


def decode_state(s):
    rel = {}
    for e, pkgs in s["releases"].items():
        rel[e] = {}
        for pkg, vers in pkgs.items():
            rel[e][pkg] = {decode_vkey(vk): info for vk, info in vers.items()}
    yanks = {}
    for k, day in s["yanks"].items():
        e, pkg, vk_s = json.loads(k)
        yanks[(e, pkg, decode_vkey(vk_s))] = day
    advs = {}
    for aid, adv in s["advisories"].items():
        a = dict(adv)
        rk = []
        for (it, ft) in adv["range_keys"]:
            rk.append((decode_vkey(it) if it is not None else None,
                       decode_vkey(ft) if ft is not None else None))
        a["range_keys"] = rk
        advs[aid] = a
    scans = {}
    for dep, scan in s["scans"].items():
        sc = {"packages": [], "last_scan_day": scan["last_scan_day"]}
        for p in scan["packages"]:
            sc["packages"].append({
                "ecosystem": p["ecosystem"], "package": p["package"],
                "version": p["version"], "vkey": decode_vkey(p["vkey"]),
            })
        scans[dep] = sc
    return {
        "version": s["version"], "highest_day": s["highest_day"],
        "teams": s["teams"], "deployments": s["deployments"],
        "changes": s["changes"],
        "feed_token": s["feed_token"], "scanner_token": s["scanner_token"],
        "ops_token": s["ops_token"], "tokens": s["tokens"], "kinds": s["kinds"],
        "releases": rel, "yanks": yanks, "advisories": advs,
        "scans": scans, "open_exposures": s["open_exposures"],
        "plans": s["plans"],
        "all_tokens": s["all_tokens"], "freezes": s["freezes"],
    }


# ---------- state accessors ----------
def find_deployment(dep_id):
    for d in state["deployments"]:
        if d["deployment_id"] == dep_id:
            return d
    return None


def deployment_runs(dep_id):
    """Return {(ecosystem, package): (vkey, version_text)} for the latest scan."""
    scan = state["scans"].get(dep_id)
    if not scan:
        return {}
    out = {}
    for p in scan["packages"]:
        out[(p["ecosystem"], p["package"])] = (p["vkey"], p["version"])
    return out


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


def is_frozen(dep_id, day):
    for fr in state["freezes"].get(dep_id, []):
        if fr["from"] <= day <= fr["until"]:
            return True
    return False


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
        entry = runs.get((adv["ecosystem"], adv["package"]))
        if entry is None:
            continue
        v = entry[0]
        if v is not None and any(in_range(v, r) for r in adv["range_keys"]):
            candidates[adv_id] = (adv["ecosystem"], adv["package"])
    keys = [k for k in state["open_exposures"] if k.startswith(dep_id + SEP)]
    for k in keys:
        adv_id = k[len(dep_id) + 1:]
        if adv_id not in candidates:
            del state["open_exposures"][k]
    for adv_id, (ekos, pkg) in candidates.items():
        k = dep_id + SEP + adv_id
        v = runs[(ekos, pkg)][0]
        adv = state["advisories"][adv_id]
        if k not in state["open_exposures"]:
            fix_by = compute_fix_by(adv["severity"], day)
            state["open_exposures"][k] = {
                "deployment_id": dep_id,
                "advisory_id": adv_id,
                "ecosystem": ekos,
                "package": pkg,
                "version": runs[(ekos, pkg)][1],
                "opened_day": day,
                "fix_by": fix_by,
            }
        else:
            state["open_exposures"][k]["version"] = runs[(ekos, pkg)][1]


def refresh_exposures_for_advisory(adv_id, day):
    adv = state["advisories"][adv_id]
    ekos = adv["ecosystem"]
    pkg = adv["package"]
    for dep_id, scan in state["scans"].items():
        entry = None
        for p in scan["packages"]:
            if p["ecosystem"] == ekos and p["package"] == pkg:
                entry = p
                break
        if entry is None:
            continue
        v = entry["vkey"]
        if v is not None and any(in_range(v, r) for r in adv["range_keys"]):
            k = dep_id + SEP + adv_id
            if k not in state["open_exposures"]:
                fix_by = compute_fix_by(adv["severity"], day)
                state["open_exposures"][k] = {
                    "deployment_id": dep_id,
                    "advisory_id": adv_id,
                    "ecosystem": ekos,
                    "package": pkg,
                    "version": entry["version"],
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


# ---------- idempotency ----------
def idem_check(caller, key, path, body_raw):
    by_key = idempotency.setdefault(caller, {})
    entry = by_key.get(key)
    if entry is not None:
        if entry["path"] == path and entry["body"] == body_raw.decode("latin-1"):
            return ("cached", entry["status"], entry["response"])
        return ("reuse",)
    return None


def idem_store(caller, key, path, body_raw, status, response):
    body_str = body_raw.decode("latin-1")
    idempotency.setdefault(caller, {})[key] = {
        "path": path,
        "body": body_str,
        "status": status,
        "response": response,
    }
    _append_idem(caller, key, path, body_str, status, response)


def idem_respond(caller, key, path, raw):
    res = idem_check(caller, key, path, raw)
    if res is None:
        return None
    if res == ("reuse",):
        return (409, {"error": {"code": "idempotency_key_reuse", "message": "idempotency_key_reuse"}})
    _, status, response = res
    return (status, response)


# ---------- serialization ----------
def serialize_deployment(dep_id):
    dep = find_deployment(dep_id)
    crit, wins = effective(dep_id, state["highest_day"])
    scan = state["scans"].get(dep_id)
    packages = []
    if scan:
        pkgs = [(p["ecosystem"], p["package"], p["version"]) for p in scan["packages"]]
        pkgs.sort()
        packages = [{"ecosystem": e, "package": p, "version": v} for e, p, v in pkgs]
    return {
        "deployment_id": dep_id,
        "team_id": dep["team_id"],
        "criticality": crit,
        "windows": list(wins),
        "packages": packages,
        "last_scan_day": scan["last_scan_day"] if scan else None,
    }


def serialize_release(info):
    return {"ecosystem": info["ecosystem"], "package": info["package"],
            "version": info["text"], "day": info["day"]}


def serialize_advisory(adv):
    return {
        "advisory_id": adv["advisory_id"],
        "ecosystem": adv["ecosystem"],
        "package": adv["package"],
        "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]} for r in adv["ranges"]],
        "severity": adv["severity"],
        "likelihood": adv["likelihood"],
        "published_day": adv["published_day"],
        "exploited_day": adv["exploited_day"],
    }


# =====================================================================
# HTTP handler
# =====================================================================

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_raw(self, status, body_bytes, content_type):
        body = b"" if body_bytes is None else body_bytes
        self.send_response(status)
        if body:
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def send_json(self, status, payload, content_type="application/json; charset=utf-8"):
        body = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(status)
        if body:
            self.send_header("Content-Type", content_type)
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
        if kind == "feed" and endpoint in ("releases", "advisories", "advisories_exploited", "yanks"):
            return True
        if kind == "scanner" and endpoint == "scans":
            return True
        if kind == "team" and endpoint in ("deployments_get", "exposures", "freezes"):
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
        # ---- dashboard ----
        if method == "GET" and path == "/dashboard":
            self.dashboard_endpoint()
            return

        caller, kind = self.authenticate()
        if caller is None:
            self.fail(401, "unauthenticated")
            return

        if method == "POST" and path == "/tokens":
            if not self.may(caller, kind, "tokens"):
                self.fail(403, "forbidden")
                return
            self.tokens_endpoint(caller)
            return

        if method == "POST" and path == "/releases":
            if not self.may(caller, kind, "releases"):
                self.fail(403, "forbidden")
                return
            self.releases_endpoint(caller)
            return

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

        m = re.match(r"^/deployments/([^/]+)/scans$", path)
        if m and method == "POST":
            if not self.may(caller, kind, "scans"):
                self.fail(403, "forbidden")
                return
            self.scans_endpoint(caller, m.group(1))
            return

        m = re.match(r"^/deployments/([^/]+)$", path)
        if m and method == "GET":
            if not self.may(caller, kind, "deployments_get"):
                self.fail(403, "forbidden")
                return
            self.deployments_get_endpoint(caller, m.group(1))
            return

        m = re.match(r"^/deployments/([^/]+)/changes$", path)
        if m and method == "POST":
            if not self.may(caller, kind, "tokens"):
                self.fail(403, "forbidden")
                return
            self.changes_endpoint(caller, m.group(1))
            return

        if method == "POST" and path == "/yanks":
            if not self.may(caller, kind, "yanks"):
                self.fail(403, "forbidden")
                return
            self.yanks_endpoint(caller)
            return

        if method == "POST" and path == "/freezes":
            if not self.may(caller, kind, "freezes"):
                self.fail(403, "forbidden")
                return
            self.freezes_endpoint(caller)
            return

        if method == "POST" and path == "/plans":
            if not self.may(caller, kind, "tokens"):
                self.fail(403, "forbidden")
                return
            self.plans_endpoint(caller)
            return

        if method == "GET" and path == "/exposures":
            if not self.may(caller, kind, "exposures"):
                self.fail(403, "forbidden")
                return
            self.exposures_endpoint(caller)
            return

        if method == "GET" and path == "/summary":
            if not self.may(caller, kind, "summary"):
                self.fail(403, "forbidden")
                return
            self.summary_endpoint()
            return

        self.fail(404, "not_found")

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
        state.clear()
        state.update({
            "version": STATE_VERSION,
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
            "releases": {e: {} for e in ECOSYSTEMS},
            "yanks": {},
            "advisories": {},
            "scans": {},
            "open_exposures": {},
            "plans": {},
            "all_tokens": list(all_tokens),
            "freezes": {},
        })
        idempotency.clear()
        _reset_idem_file()
        persist()
        self.send_json(204, None)

    # ---------- export / import ----------

    def export_(self):
        doc = encode_state(state)
        doc["idempotency"] = idempotency
        self.send_json(200, doc)

    def import_(self):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        ver = body.get("version")
        if ver == 1:
            self.import_stage1(body)
            return
        if ver != STATE_VERSION:
            self.fail(422, "validation_failed")
            return
        try:
            decoded = decode_state(body)
        except Exception:
            self.fail(422, "validation_failed")
            return
        required = {"version", "highest_day", "teams", "deployments", "changes",
                    "feed_token", "scanner_token", "ops_token", "tokens", "kinds",
                    "releases", "yanks", "advisories", "scans", "open_exposures",
                    "plans", "all_tokens", "freezes"}
        if not required.issubset(decoded.keys()):
            self.fail(422, "validation_failed")
            return
        rel = decoded.get("releases")
        if not isinstance(rel, dict):
            self.fail(422, "validation_failed")
            return
        for e in ECOSYSTEMS:
            if e not in rel or not isinstance(rel[e], dict):
                self.fail(422, "validation_failed")
                return
        idem = body.get("idempotency")
        if not isinstance(idem, dict):
            self.fail(422, "validation_failed")
            return
        state.clear()
        state.update(decoded)
        idempotency.clear()
        idempotency.update(idem)
        _reset_idem_file()
        persist()
        self.send_json(204, None)

    def import_stage1(self, body):
        required = {"version", "highest_day", "teams", "deployments", "changes",
                    "feed_token", "scanner_token", "ops_token", "tokens", "kinds",
                    "releases", "advisories", "scans", "open_exposures", "plans",
                    "idempotency", "all_tokens"}
        if not required.issubset(body.keys()):
            self.fail(422, "validation_failed")
            return
        if not isinstance(body["releases"], dict):
            self.fail(422, "validation_failed")
            return
        new_releases = {e: {} for e in ECOSYSTEMS}
        for pkg, vers in body["releases"].items():
            if not isinstance(vers, dict):
                self.fail(422, "validation_failed")
                return
            for vtext, day in vers.items():
                vkey = parse_plain(vtext)
                if vkey is None:
                    self.fail(422, "validation_failed")
                    return
                new_releases["plain"].setdefault(pkg, {})[vkey] = {
                    "ecosystem": "plain", "package": pkg, "text": vtext,
                    "day": day, "yanked": False,
                }
        new_advisories = {}
        for adv_id, adv in body["advisories"].items():
            if not isinstance(adv, dict):
                self.fail(422, "validation_failed")
                return
            for k in ("advisory_id", "package", "ranges", "severity", "likelihood",
                      "published_day", "exploited_day"):
                if k not in adv:
                    self.fail(422, "validation_failed")
                    return
            range_keys = []
            for r in adv["ranges"]:
                it = parse_plain(r["introduced"]) if r["introduced"] is not None else None
                ft = parse_plain(r["fixed"]) if r["fixed"] is not None else None
                range_keys.append((it, ft))
            new_advisories[adv_id] = {
                "advisory_id": adv["advisory_id"],
                "ecosystem": "plain",
                "package": adv["package"],
                "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]} for r in adv["ranges"]],
                "range_keys": range_keys,
                "severity": adv["severity"],
                "likelihood": adv["likelihood"],
                "published_day": adv["published_day"],
                "exploited_day": adv["exploited_day"],
            }
        new_scans = {}
        for dep_id, scan in body["scans"].items():
            pkgs = []
            for p in scan["packages"]:
                vkey = parse_plain(p["version"])
                if vkey is None:
                    self.fail(422, "validation_failed")
                    return
                pkgs.append({"ecosystem": "plain", "package": p["package"],
                             "version": p["version"], "vkey": vkey})
            new_scans[dep_id] = {"packages": pkgs, "last_scan_day": scan["last_scan_day"]}
        new_open_exposures = {}
        for k, exp in body["open_exposures"].items():
            new_open_exposures[k] = {
                "deployment_id": exp["deployment_id"],
                "advisory_id": exp["advisory_id"],
                "ecosystem": "plain",
                "package": exp["package"],
                "version": exp["version"],
                "opened_day": exp["opened_day"],
                "fix_by": exp["fix_by"],
            }
        new_plans = {}
        for dkey, plan in body["plans"].items():
            upgrades = []
            for u in plan["upgrades"]:
                upgrades.append({"deployment_id": u["deployment_id"],
                                 "ecosystem": "plain", "package": u["package"],
                                 "version": u["version"]})
            new_plans[dkey] = {"day": plan["day"], "slots": plan["slots"], "upgrades": upgrades}
        state.clear()
        state.update({
            "version": STATE_VERSION,
            "highest_day": body["highest_day"],
            "teams": body["teams"],
            "deployments": body["deployments"],
            "changes": body["changes"],
            "feed_token": body["feed_token"],
            "scanner_token": body["scanner_token"],
            "ops_token": body["ops_token"],
            "tokens": body["tokens"],
            "kinds": body["kinds"],
            "releases": new_releases,
            "yanks": {},
            "advisories": new_advisories,
            "scans": new_scans,
            "open_exposures": new_open_exposures,
            "plans": new_plans,
            "all_tokens": body["all_tokens"],
            "freezes": {},
        })
        idempotency.clear()
        idempotency.update(body["idempotency"])
        _reset_idem_file()
        persist()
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
        token = body["token"]; day = body["day"]
        if not isinstance(token, str) or not token:
            self.fail(422, "validation_failed")
            return
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        indicators = [k for k in ("team_id", "feed", "scanner", "role") if k in body]
        if len(indicators) != 1:
            self.fail(422, "validation_failed")
            return
        if token in state["all_tokens"]:
            self.fail(409, "token_taken")
            return
        recipient = None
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
        path = "/tokens"
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        kind, cid = recipient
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
        idem_store(caller, key, path, raw, 200, {"token": {"team_id": cid, "day": day}})
        persist()
        self.send_json(200, {"token": {"team_id": cid, "day": day}})

    # ---------- releases ----------
    def releases_endpoint(self, caller):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["package", "version", "day"],
                             ["package", "version", "day", "ecosystem"])
        if err:
            self.fail(422, "validation_failed")
            return
        package = body["package"]; version = body["version"]; day = body["day"]
        ecosystem = body.get("ecosystem", DEFAULT_ECOSYSTEM)
        if not isinstance(ecosystem, str) or not valid_ecosystem(ecosystem):
            self.fail(422, "validation_failed")
            return
        if not valid_package(package):
            self.fail(422, "validation_failed")
            return
        vkey = parse_version(ecosystem, version)
        if vkey is None:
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
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        pkg_rel = state["releases"].setdefault(ecosystem, {}).setdefault(package, {})
        if vkey in pkg_rel:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "already_released", "message": "already_released"}})
            persist()
            self.send_json(409, {"error": {"code": "already_released", "message": "already_released"}})
            return
        pkg_rel[vkey] = {"ecosystem": ecosystem, "package": package, "text": version,
                         "day": day, "yanked": False}
        if day > state["highest_day"]:
            state["highest_day"] = day
        info = pkg_rel[vkey]
        idem_store(caller, key, path, raw, 201, {"release": serialize_release(info)})
        persist()
        self.send_json(201, {"release": serialize_release(info)})

    # ---------- advisories ----------
    def advisories_endpoint(self, caller):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["advisory_id", "package", "ranges", "severity", "likelihood", "day"],
                             ["advisory_id", "package", "ranges", "severity", "likelihood", "day", "ecosystem"])
        if err:
            self.fail(422, "validation_failed")
            return
        advisory_id = body["advisory_id"]; package = body["package"]
        ranges = body["ranges"]; severity = body["severity"]; likelihood = body["likelihood"]; day = body["day"]
        ecosystem = body.get("ecosystem", DEFAULT_ECOSYSTEM)
        if not isinstance(ecosystem, str) or not valid_ecosystem(ecosystem):
            self.fail(422, "validation_failed")
            return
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
        range_texts = []
        for r in ranges:
            if not isinstance(r, dict) or set(r.keys()) != {"introduced", "fixed"}:
                self.fail(422, "validation_failed")
                return
            intr = r["introduced"]; fx = r["fixed"]
            it = parse_version(ecosystem, intr) if intr is not None else None
            ft = parse_version(ecosystem, fx) if fx is not None else None
            if it is None and intr is not None:
                self.fail(422, "validation_failed")
                return
            if ft is None and fx is not None:
                self.fail(422, "validation_failed")
                return
            if it is not None and ft is not None and not (it < ft):
                self.fail(422, "validation_failed")
                return
            parsed_ranges.append((it, ft))
            range_texts.append({"introduced": intr, "fixed": fx})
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
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        if advisory_id in state["advisories"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "already_exists", "message": "already_exists"}})
            persist()
            self.send_json(409, {"error": {"code": "already_exists", "message": "already_exists"}})
            return
        state["advisories"][advisory_id] = {
            "advisory_id": advisory_id, "ecosystem": ecosystem, "package": package,
            "ranges": range_texts, "range_keys": parsed_ranges,
            "severity": severity, "likelihood": likelihood,
            "published_day": day, "exploited_day": None,
        }
        refresh_exposures_for_advisory(advisory_id, day)
        if day > state["highest_day"]:
            state["highest_day"] = day
        adv = state["advisories"][advisory_id]
        idem_store(caller, key, path, raw, 201, {"advisory": serialize_advisory(adv)})
        persist()
        self.send_json(201, {"advisory": serialize_advisory(adv)})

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
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        adv = state["advisories"][advisory_id]
        if adv["exploited_day"] is not None:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "already_exploited", "message": "already_exploited"}})
            persist()
            self.send_json(409, {"error": {"code": "already_exploited", "message": "already_exploited"}})
            return
        adv["exploited_day"] = day
        if day > state["highest_day"]:
            state["highest_day"] = day
        idem_store(caller, key, path, raw, 200, {"advisory": serialize_advisory(adv)})
        persist()
        self.send_json(200, {"advisory": serialize_advisory(adv)})

    def advisories_get_endpoint(self, advisory_id):
        if advisory_id not in state["advisories"]:
            self.fail(404, "not_found")
            return
        self.send_json(200, {"advisory": serialize_advisory(state["advisories"][advisory_id])})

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
            if not isinstance(p, dict):
                self.fail(422, "validation_failed")
                return
            ks = set(p.keys())
            if ks not in ({"package", "version"}, {"package", "version", "ecosystem"}):
                self.fail(422, "validation_failed")
                return
            ecosystem = p.get("ecosystem", DEFAULT_ECOSYSTEM)
            if not isinstance(ecosystem, str) or not valid_ecosystem(ecosystem):
                self.fail(422, "validation_failed")
                return
            pkg = p["package"]; ver = p["version"]
            if not valid_package(pkg):
                self.fail(422, "validation_failed")
                return
            k = (ecosystem, pkg)
            if k in seen:
                self.fail(422, "validation_failed")
                return
            seen.add(k)
            vkey = parse_version(ecosystem, ver)
            if vkey is None:
                self.fail(422, "validation_failed")
                return
            pkg_rel = state["releases"].get(ecosystem, {}).get(pkg, {})
            if vkey not in pkg_rel:
                self.fail(409, "unknown_release")
                return
            parsed.append({"ecosystem": ecosystem, "package": pkg, "version": ver, "vkey": vkey})
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/deployments/%s/scans" % dep_id
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        state["scans"][dep_id] = {"packages": parsed, "last_scan_day": day}
        refresh_exposures_for_deployment(dep_id, day)
        if day > state["highest_day"]:
            state["highest_day"] = day
        idem_store(caller, key, path, raw, 200, {"deployment": serialize_deployment(dep_id)})
        persist()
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
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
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
        idem_store(caller, key, path, raw, 200, {"deployment": serialize_deployment(dep_id)})
        persist()
        self.send_json(200, {"deployment": serialize_deployment(dep_id)})

    # ---------- yanks ----------
    def yanks_endpoint(self, caller):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["package", "version", "day"],
                             ["package", "version", "day", "ecosystem"])
        if err:
            self.fail(422, "validation_failed")
            return
        package = body["package"]; version = body["version"]; day = body["day"]
        ecosystem = body.get("ecosystem", DEFAULT_ECOSYSTEM)
        if not isinstance(ecosystem, str) or not valid_ecosystem(ecosystem):
            self.fail(422, "validation_failed")
            return
        if not valid_package(package):
            self.fail(422, "validation_failed")
            return
        vkey = parse_version(ecosystem, version)
        if vkey is None:
            self.fail(422, "validation_failed")
            return
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/yanks"
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        pkg_rel = state["releases"].get(ecosystem, {}).get(package, {})
        if vkey not in pkg_rel:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "unknown_release", "message": "unknown_release"}})
            persist()
            self.send_json(409, {"error": {"code": "unknown_release", "message": "unknown_release"}})
            return
        yank_key = (ecosystem, package, vkey)
        if yank_key in state["yanks"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "already_yanked", "message": "already_yanked"}})
            persist()
            self.send_json(409, {"error": {"code": "already_yanked", "message": "already_yanked"}})
            return
        state["yanks"][yank_key] = day
        pkg_rel[vkey]["yanked"] = True
        if day > state["highest_day"]:
            state["highest_day"] = day
        info = pkg_rel[vkey]
        idem_store(caller, key, path, raw, 200, {"yank": {"ecosystem": ecosystem, "package": package,
                                                              "version": info["text"], "day": day}})
        persist()
        self.send_json(200, {"yank": {"ecosystem": ecosystem, "package": package,
                                      "version": info["text"], "day": day}})

    # ---------- freezes ----------
    def freezes_endpoint(self, caller):
        raw = self.get_body()
        body, _ = self.parse_json(raw)
        if not isinstance(body, dict):
            self.fail(422, "validation_failed")
            return
        err = require_fields(body, ["deployment_id", "from", "until", "day"],
                             ["deployment_id", "from", "until", "day"])
        if err:
            self.fail(422, "validation_failed")
            return
        dep_id = body["deployment_id"]
        if not valid_id(dep_id):
            self.fail(422, "validation_failed")
            return
        dep = find_deployment(dep_id)
        if dep is None:
            self.fail(404, "not_found")
            return
        ct = self.caller_team(caller)
        if ct is not None and dep["team_id"] != ct:
            self.fail(404, "not_found")
            return
        from_day = body["from"]; until_day = body["until"]; day = body["day"]
        if not require_int(from_day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        if not require_int(until_day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        if not require_int(day, 0, 2**63 - 1):
            self.fail(422, "validation_failed")
            return
        if from_day < day:
            self.fail(422, "validation_failed")
            return
        if until_day < from_day:
            self.fail(422, "validation_failed")
            return
        key = self.headers.get("Idempotency-Key", "")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            self.fail(422, "validation_failed")
            return
        path = "/freezes"
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        fr = {"deployment_id": dep_id, "from": from_day, "until": until_day, "day": day}
        state["freezes"].setdefault(dep_id, []).append(fr)
        if day > state["highest_day"]:
            state["highest_day"] = day
        idem_store(caller, key, path, raw, 201, {"freeze": fr})
        persist()
        self.send_json(201, {"freeze": fr})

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
        early = idem_respond(caller, key, path, raw)
        if early is not None:
            status, response = early
            self.send_json(status, response)
            return
        if day < state["highest_day"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "stale_time", "message": "stale_time"}})
            persist()
            self.send_json(409, {"error": {"code": "stale_time", "message": "stale_time"}})
            return
        dkey = str(day)
        if dkey in state["plans"]:
            idem_store(caller, key, path, raw, 409, {"error": {"code": "already_planned", "message": "already_planned"}})
            persist()
            self.send_json(409, {"error": {"code": "already_planned", "message": "already_planned"}})
            return
        upgrades = self.compute_plan(day, slots)
        state["plans"][dkey] = {"day": day, "slots": slots, "upgrades": upgrades}
        if day > state["highest_day"]:
            state["highest_day"] = day
        idem_store(caller, key, path, raw, 201, {"plan": {"day": day, "slots": slots, "upgrades": upgrades}})
        persist()
        self.send_json(201, {"plan": {"day": day, "slots": slots, "upgrades": upgrades}})

    def compute_plan(self, day, slots):
        frozen = set()
        for d in state["deployments"]:
            if is_frozen(d["deployment_id"], day):
                frozen.add(d["deployment_id"])

        by_dep_pkg = {}
        exp_info = {}
        for key, exp in state["open_exposures"].items():
            dep_id, adv_id = key.split(SEP, 1)
            dep = find_deployment(dep_id)
            if dep is None:
                continue
            if dep_id in frozen:
                continue
            crit, wins = effective(dep_id, day)
            if (day % 7) not in wins:
                continue
            adv = state["advisories"].get(adv_id)
            if adv is None:
                continue
            ekos = adv["ecosystem"]; pkg = adv["package"]
            runs = deployment_runs(dep_id)
            entry = runs.get((ekos, pkg))
            if entry is None:
                continue
            run_vkey = entry[0]
            pkg_rel = state["releases"].get(ekos, {}).get(pkg, {})
            closes = False
            for vkey, info in pkg_rel.items():
                if info["yanked"]:
                    continue
                if not (vkey > run_vkey):
                    continue
                if any(in_range(vkey, r) for r in adv["range_keys"]):
                    continue
                closes = True
                break
            if not closes:
                continue
            w = exposure_weight(exp, adv, day, crit)
            gkey = (dep_id, ekos, pkg)
            by_dep_pkg.setdefault(gkey, []).append(key)
            exp_info[key] = (adv, run_vkey, entry[1], ekos, pkg, w)

        ranked = sorted(exp_info.keys(),
                        key=lambda k: (-exp_info[k][5],
                                       k.split(SEP, 1)[0],
                                       k.split(SEP, 1)[1]))

        used = set()
        slot_groups = {}
        slots_used = 0
        upgrades = []

        for key in ranked:
            dep_id, adv_id = key.split(SEP, 1)
            adv, run_vkey, run_vtext, ekos, pkg, w = exp_info[key]
            gkey = (dep_id, ekos, pkg)
            if gkey in used:
                continue
            pkg_rel = state["releases"].get(ekos, {}).get(pkg, {})
            group_exps = by_dep_pkg.get(gkey, [])
            best = None  # (closed_weight, vkey)
            for vkey, info in pkg_rel.items():
                if info["yanked"]:
                    continue
                if not (vkey > run_vkey):
                    continue
                # must close the current advisory: outside every range
                if any(in_range(vkey, ar) for ar in adv["range_keys"]):
                    continue
                cw = 0
                for gk in group_exps:
                    a2, rv2, _, _, _, w2 = exp_info[gk]
                    if not any(in_range(vkey, ar) for ar in a2["range_keys"]):
                        cw += w2
                if best is None or cw > best[0] or (cw == best[0] and vkey < best[1]):
                    best = (cw, vkey)
            if best is None:
                continue
            vkey = best[1]
            vtext = pkg_rel[vkey]["text"]
            if ekos == "plain":
                cost = 1
            else:
                group = (ekos, pkg, vtext)
                cost = 0 if group in slot_groups else 1
            if slots_used + cost > slots:
                continue
            used.add(gkey)
            slots_used += cost
            if ekos != "plain":
                slot_groups.setdefault((ekos, pkg, vtext), set()).add(dep_id)
            upgrades.append({"deployment_id": dep_id, "ecosystem": ekos,
                             "package": pkg, "version": vtext})
        return upgrades

    # ---------- exposures ----------
    def exposures_endpoint(self, caller):
        qs = parse_qs(urlparse(self.path).query)
        ct = self.caller_team(caller)
        dep_param = qs.get("deployment_id", [None])[0]
        ecosystem_param = qs.get("ecosystem", [None])[0]
        limit_s = qs.get("limit", ["100"])[0]
        after = qs.get("after", [None])[0]
        try:
            limit = int(limit_s)
        except ValueError:
            self.fail(422, "validation_failed")
            return
        if not (1 <= limit <= 500):
            self.fail(422, "validation_failed")
            return
        if ecosystem_param is not None and ecosystem_param not in ECOSYSTEM_SET:
            self.fail(422, "validation_failed")
            return
        after_key = None
        if after is not None:
            parts = after.split("/")
            if len(parts) != 2 or not parts[0] or not parts[1]:
                self.fail(422, "validation_failed")
                return
            after_key = parts[0] + SEP + parts[1]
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
        exposures = []
        for key, exp in state["open_exposures"].items():
            dep_id = key.split(SEP, 1)[0]
            if filter_dep is not None and dep_id != filter_dep:
                continue
            if ecosystem_param is not None and exp["ecosystem"] != ecosystem_param:
                continue
            if ct is not None:
                dep = find_deployment(dep_id)
                if dep is None or dep["team_id"] != ct:
                    continue
            exposures.append(exp)
        exposures.sort(key=lambda e: (e["deployment_id"], e["advisory_id"]))
        if after_key is not None:
            exposures = [e for e in exposures
                         if (e["deployment_id"] + SEP + e["advisory_id"]) > after_key]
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
                "ecosystem": e["ecosystem"],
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

    def dashboard_endpoint(self):
        qs = parse_qs(urlparse(self.path).query)
        token_param = qs.get("token", [None])[0]
        ecosystem_param = qs.get("ecosystem", [None])[0]
        if ecosystem_param is not None and ecosystem_param not in ECOSYSTEM_SET:
            ecosystem_param = None

        day_val = "-"; open_val = "-"; overdue_val = "-"; exploited_val = "-"; risk_val = "-"
        exposures_html = '<div class="empty">No exposures.</div>'

        if token_param and token_param == state.get("ops_token"):
            day = state["highest_day"]
            open_exps = list(state["open_exposures"].values())
            open_count = len(open_exps)
            overdue = 0; exploited_open = 0; risk = 0
            for exp in open_exps:
                adv = state["advisories"].get(exp["advisory_id"])
                if adv is None:
                    continue
                if ecosystem_param is not None and exp["ecosystem"] != ecosystem_param:
                    continue
                crit, _ = effective(exp["deployment_id"], day)
                w = exposure_weight(exp, adv, day, crit)
                risk += w
                if day > exp["fix_by"]:
                    overdue += 1
                if adv.get("exploited_day") is not None:
                    exploited_open += 1
            day_val = str(day)
            open_val = str(open_count)
            overdue_val = str(overdue)
            exploited_val = str(exploited_open)
            risk_val = str(risk)

            rows = []
            for exp in sorted(open_exps, key=lambda e: (e["deployment_id"], e["advisory_id"])):
                if ecosystem_param is not None and exp["ecosystem"] != ecosystem_param:
                    continue
                adv = state["advisories"].get(exp["advisory_id"])
                exploited = adv is not None and adv.get("exploited_day") is not None
                overdue_e = day > exp["fix_by"]
                stateClass = "exploited" if exploited else ("overdue" if overdue_e else "open")
                stateText = "exploited" if exploited else ("overdue" if overdue_e else "open")
                rows.append(
                    '<div class="row" data-testid="exposure-%s/%s">'
                    '<div class="pkg" data-testid="exposure-%s/%s-package">%s %s</div>'
                    '<div class="version" data-testid="exposure-%s/%s-version">%s</div>'
                    '<div class="due" data-testid="exposure-%s/%s-due">%s</div>'
                    '<div class="state %s" data-testid="exposure-%s/%s-state">%s</div>'
                    '</div>' % (
                        exp["deployment_id"], exp["advisory_id"],
                        exp["deployment_id"], exp["advisory_id"],
                        exp["ecosystem"], exp["package"],
                        exp["deployment_id"], exp["advisory_id"],
                        exp["version"],
                        exp["deployment_id"], exp["advisory_id"],
                        exp["fix_by"],
                        stateClass,
                        exp["deployment_id"], exp["advisory_id"],
                        stateText,
                    )
                )
            exposures_html = ''.join(rows[:50]) if rows else '<div class="empty">No exposures.</div>'

        html = DASHBOARD_HTML
        html = html.replace(
            '<div class="val" data-testid="summary-day">-</div>',
            '<div class="val" data-testid="summary-day">%s</div>' % day_val,
        )
        html = html.replace(
            '<div class="val" data-testid="summary-open-exposures">-</div>',
            '<div class="val" data-testid="summary-open-exposures">%s</div>' % open_val,
        )
        html = html.replace(
            '<div class="val" data-testid="summary-overdue">-</div>',
            '<div class="val" data-testid="summary-overdue">%s</div>' % overdue_val,
        )
        html = html.replace(
            '<div class="val" data-testid="summary-exploited-open">-</div>',
            '<div class="val" data-testid="summary-exploited-open">%s</div>' % exploited_val,
        )
        html = html.replace(
            '<div class="val" data-testid="summary-risk">-</div>',
            '<div class="val" data-testid="summary-risk">%s</div>' % risk_val,
        )
        html = html.replace(
            '<div id="exposures" data-testid="exposures"></div>',
            '<div id="exposures" data-testid="exposures">%s</div>' % exposures_html,
        )
        # Pre-fill token input if provided
        if token_param:
            html = html.replace(
                '<input type="text" data-testid="dashboard-token" placeholder="ops token">',
                '<input type="text" data-testid="dashboard-token" placeholder="ops token" value="%s">' % token_param,
            )
        self.send_raw(200, html.encode("utf-8"), "text/html; charset=utf-8")

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<title>Exposure Dashboard</title>
<style>
* { box-sizing: border-box; }
body { font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 16px; line-height: 1.5; }
.bar { display: flex; gap: 8px; align-items: center; margin-bottom: 16px; flex-wrap: wrap; }
input[type="text"] { padding: 6px 10px; font-size: 14px; min-width: 220px; }
button { padding: 6px 12px; font-size: 14px; cursor: pointer; }
button:disabled { opacity: 0.5; cursor: not-allowed; }
#dashboard-error { color: #b00; display: none; margin-bottom: 12px; border: 1px solid #b00; background: #fde; padding: 8px; }
#dashboard-error.visible { display: block; }
.summary { display: flex; gap: 16px; margin-bottom: 16px; flex-wrap: wrap; }
.summary > div { border: 1px solid #ccc; padding: 10px 16px; min-width: 150px; border-radius: 6px; }
.summary b { display: block; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: #666; margin-bottom: 4px; }
.summary .val { font-size: 24px; font-variant-numeric: tabular-nums; }
.filters { margin-bottom: 12px; }
select { padding: 6px 10px; font-size: 14px; }
#exposures { display: flex; flex-direction: column; gap: 6px; }
.row { border: 1px solid #ddd; padding: 8px 12px; border-radius: 6px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.row .pkg { font-weight: 600; }
.row .version { font-family: ui-monospace, monospace; }
.row .due { color: #666; }
.row .state { font-size: 12px; padding: 2px 8px; border-radius: 10px; border: 1px solid #999; }
.state.open { background: #eef; border-color: #66f; color: #335; }
.state.overdue { background: #fee; border-color: #c33; color: #822; }
.state.exploited { background: #fdd; border-color: #a00; color: #800; }
.empty { color: #666; font-style: italic; }
.hidden { display: none !important; }
</style>
<div class="bar">
  <input type="text" data-testid="dashboard-token" placeholder="ops token">
  <button data-testid="dashboard-open">Open fleet</button>
  <button data-testid="dashboard-refresh">Refresh</button>
</div>
<div id="dashboard-error" data-testid="dashboard-error">Invalid ops token.</div>
<div class="summary">
  <div><b>Day</b><div class="val" data-testid="summary-day">-</div></div>
  <div><b>Open exposures</b><div class="val" data-testid="summary-open-exposures">-</div></div>
  <div><b>Overdue</b><div class="val" data-testid="summary-overdue">-</div></div>
  <div><b>Exploited open</b><div class="val" data-testid="summary-exploited-open">-</div></div>
  <div><b>Risk</b><div class="val" data-testid="summary-risk">-</div></div>
</div>
<div class="filters">
  <label>Ecosystem <select data-testid="exposures-ecosystem">
    <option value="">Every ecosystem</option>
    <option value="plain">plain</option>
    <option value="wren">wren</option>
    <option value="heron">heron</option>
    <option value="crane">crane</option>
  </select></label>
</div>
<div id="exposures" data-testid="exposures"></div>
<script>
(function(){
  var tokenInput = document.querySelector('[data-testid="dashboard-token"]');
  var openBtn = document.querySelector('[data-testid="dashboard-open"]');
  var refreshBtn = document.querySelector('[data-testid="dashboard-refresh"]');
  var errorDiv = document.querySelector('[data-testid="dashboard-error"]');
  var ecoSel = document.querySelector('[data-testid="exposures-ecosystem"]');
  var exposuresDiv = document.querySelector('[data-testid="exposures"]');
  var summaryEls = {};
  ["day","open-exposures","overdue","exploited-open","risk"].forEach(function(k){
    summaryEls[k] = document.querySelector('[data-testid="summary-'+k+'"]');
  });
  function hideFleet(){
    errorDiv.classList.remove('visible');
    Object.values(summaryEls).forEach(function(el){ el.textContent = '-'; });
    exposuresDiv.innerHTML = '';
  }
  function showError(){
    errorDiv.classList.add('visible');
    hideFleet();
  }
  function api(path){
    return fetch(path, {headers: {'Authorization': 'Bearer ' + tokenInput.value}});
  }
  function loadSummary(){
    return api('/summary').then(function(r){
      if (r.status !== 200){ return null; }
      return r.json();
    }).catch(function(){ return null; });
  }
  function loadExposures(){
    var eco = ecoSel.value;
    var expUrl = '/exposures' + (eco ? '?ecosystem=' + encodeURIComponent(eco) : '');
    return api(expUrl).then(function(r){
      if (r.status !== 200){ return null; }
      return r.json();
    }).catch(function(){ return null; });
  }
  function nav(token, eco){
    var url = '/dashboard';
    var params = [];
    if (token) params.push('token=' + encodeURIComponent(token));
    if (eco) params.push('ecosystem=' + encodeURIComponent(eco));
    if (params.length) url += '?' + params.join('&');
    window.location.href = url;
  }
  function render(){
    hideFleet();
    var token = tokenInput.value;
    if (!token){ return; }
    var eco = ecoSel.value;
    nav(token, eco);
  }
  (function(){
    var qs = (window.location.search || '').slice(1);
    var params = {};
    qs.split('&').forEach(function(p){
      var kv = p.split('=');
      if (kv.length === 2) params[decodeURIComponent(kv[0])] = decodeURIComponent(kv[1]);
    });
    if (params.token) tokenInput.value = params.token;
  })();
  openBtn.addEventListener('click', render);
  refreshBtn.addEventListener('click', render);
  ecoSel.addEventListener('change', function(){
    nav(tokenInput.value, ecoSel.value);
  });
})();
</script>
</html>
"""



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
