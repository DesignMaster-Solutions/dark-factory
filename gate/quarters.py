"""Play whole simulated quarters against a built stage folder with the event kit's own simulator.

The shipped sample is a few percent of each suite: Exposure run 10 claimed stage 1 on it and broke a rule in the first
days of every quarter. Each quarter here restarts the service once, on its own day, repeats a request after it and ends with the
kit's audit; from stage 2 on, one quarter starts on the previous folder and moves over by export and import.
Prints one QUARTER line each and the loss against the specification's starting policy. A broken rule comes with the
requests that led to it, a server error with what the service printed. Exit 1 on a broken rule or on plans that lose too much.
usage: <kit>/.venv/bin/python quarters.py <kit> <track> <stage> <repo>
DF_SEEDS="7 8 9" changes the quarters, DF_QUARTER_SECONDS the time they may take, DF_MAX_LOSS the accepted share of the starting policy's loss in percent.
starting-loss.json keeps that loss per track, stage and seed (20 s each from stage 3); a missing one is worked out."""
import ast
import importlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

RESTART_DAYS, MOVE_DAY = (1, 20, 35), 30  # one at once: a service that keeps nothing on disk shows it first
KNOWN = Path(__file__).with_name("starting-loss.json")


class Slow(Exception):
    """The quarter ran out of its own time."""


def make(sim, seed):
    """A quarter of the stage; later stages have several profiles, one per seed in turn."""
    profiles = getattr(sim, "PROFILES", None)
    return sim.make_quarter(seed, profile=profiles[seed % len(profiles)]) if profiles else sim.make_quarter(seed)


def starting_policy(world, slots):
    """The plan the specification's starting policy makes, from what the simulator has told a service.
    shortcut: from stage 3 the set added when no single upgrade fits is the simulator's first, not the fewest."""
    plan, done = [], set()

    def rank(row):
        d, a, e = row
        return -world.risk(world.day, [(d, a, world.due(a, e["opened_day"], world.day))]), d, a

    def add(upgrades):
        plan.extend(upgrades)
        done.update((u["deployment_id"], world.key_of(u)) for u in upgrades)

    listed = sorted((r for r in world.pairs() if world.windowed(r[0]) and world.owed(r[0], r[1])), key=rank)
    targets = {}
    for d, a, e in listed:
        found = world.closers(a, e)
        for i in range(1, len(found)):  # insertion sort: the simulator only says which of two is older
            while i and world.older(e["package"], found[i], found[i - 1]):
                found[i - 1:i + 1] = found[i], found[i - 1]
                i -= 1
        targets[d, a] = found
    while True:
        added = False
        for d, a, e in listed:
            if (d, e["package"]) in done:
                continue
            for v in targets[d, a]:
                one = {"deployment_id": d, **world.named(e["package"]), "version": v}
                if world.cost(plan + [one]) <= slots and \
                        world.conflict([u for u in plan if u["deployment_id"] == d] + [one]) is None:
                    add([one])
                    added = True
                    break
        if world.stage < 3:
            return plan
        if added:
            continue
        for d, a, e in listed:
            group = (d, e["package"]) not in done and targets[d, a] and \
                world.closing(plan, slots, done, d, targets[d, a], e["package"])
            if group:
                add(group)
                break
        else:
            return plan


def starting_loss(sim, quarter, stage):
    class Baseline(sim.World):
        def send(self, path, token, body, *expected):
            self.sequence += 1
            self.accepted = max(self.accepted, body["day"])
            return {"plan": {**body, "upgrades": starting_policy(self, body["slots"])}} if path == "/plans" else {}

        def compare(self):
            pass

        def rows_at(self, day):  # reads of the past cost time and never change a loss
            return []
    return Baseline(quarter, SimpleNamespace(reset=lambda body: None), stage).play().loss


def history(error, told):
    """The requests that named the ids of the first row in the message, oldest first, and any restart. A refusal has no
    row: then the ones that named the caller's token, and the refused one. Dates alone are not enough: in
    Exposure run 11 the Builder moved one day back and forth for two hours without seeing the events behind it."""
    try:
        row = ast.literal_eval(re.search(r"\{[^{}]*\}", str(error)).group())
    except (AttributeError, SyntaxError, ValueError):
        row = {}
    ids = {v for k, v in row.items() if k.endswith("_id") and isinstance(v, str)}
    last = next((entry for entry in reversed(told) if entry[1] is not None), None)
    if not ids and last:
        row, ids = {}, {last[2]}

    def about(item):  # of a scan, only the package in question
        return not isinstance(item, dict) or "package" not in row or item.get("package") in (None, row["package"])
    lines = []
    for entry in told:
        path, body, _ = entry
        if body is None:
            lines.append(f"  ({path})")
        elif (entry is last and not row) or ids & set(re.findall(r"[\w.-]+", path + json.dumps(body))):
            body = {k: [i for i in v if about(i)] if isinstance(v, list) else v for k, v in body.items()}
            lines.append(f"  POST {path} {json.dumps(body)}"[:400])
    if len(lines) > 14:
        lines[4:-10] = [f"  ... {len(lines) - 14} more ..."]
    if not lines:
        return ""
    other = f", only its package {row['package']}" if "package" in row else ""
    return "\n".join(["", f"What the service was told about {', '.join(sorted(ids))} in this quarter{other}, in order:", *lines])


def printed(text):
    """What the service wrote about its own failure: from its last traceback on, or its last lines."""
    lines = text.rstrip().splitlines()
    marks = [i for i, line in enumerate(lines) if "Traceback (most recent call last)" in line]
    lines = lines[marks[-1]:][:25] if marks else lines[-8:]
    return "\n".join(["", "The service's own log at that moment:", *(f"  {line[:300]}" for line in lines or ["(empty)"])])


def main():
    kit, track, stage, repo = Path(sys.argv[1]).resolve(), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]).resolve()
    tests = kit / "challenges" / track / "test"
    if not (tests / f"world_{stage}.py").is_file():
        print("Quarters: this track has no simulator")
        return 0
    sys.path[:0] = [str(kit), str(tests)]
    from harness import docker_driver as dd
    known = json.loads(KNOWN.read_text()) if KNOWN.is_file() else {}
    limit = float(os.environ.get("DF_MAX_LOSS", "75"))
    # A seat's command ends at 10 minutes, and a check that dies there says nothing (Exposure run 12).
    allowed = float(os.environ.get("DF_QUARTER_SECONDS", "450"))
    images, containers = {}, []

    def ended(*_):  # a killed check skips finally, and its containers would stay
        for name in list(containers):
            dd.stop(name)
        os._exit(143)
    signal.signal(signal.SIGTERM, ended)

    def start(n):
        name, url, _ = dd.start_service(images[n])
        containers.append(name)
        dd.wait_healthy(url, container=name)
        return name, url

    def play(seed, moved, restart, told, live):
        sim = importlib.import_module(f"world_{stage - moved}")
        quarter = make(sim, seed)
        name, url = start(stage - moved)
        live.append(name)
        http = sim.Http(url)
        world = sim.World(quarter, http, stage - moved)
        send = world.send

        def recorded(path, token, body, *expected):
            told.append((path, body, token))
            return send(path, token, body, *expected)
        world.send = recorded
        days, began = [], time.monotonic()
        while not world.finished():
            days.append(time.monotonic() - began)
            if days[-1] > allowed:
                raise Slow(
                    f"too slow: stopped on day {world.day} of {len(quarter['days'])} after {days[-1]:.0f} s, with every "
                    f"rule kept until then. Its first 10 days took {days[min(10, len(days) - 1)]:.1f} s and the last 10 "
                    f"{days[-1] - days[-min(11, len(days))]:.1f} s. An answer must not cost more the more the service "
                    "knows: look at what each request reads, writes to disk and prints again.")
            if moved and world.day == MOVE_DAY:
                told.append((f"moved to stage {stage} by export and import on day {MOVE_DAY}", None, None))
                document = http.client.get("/_test/export", timeout=10).json()
                name, url = start(stage)
                live.append(name)
                http = world.service = sim.Http(url)
                answer = http.client.post("/_test/import", json=document, timeout=10)
                if answer.status_code != 204:
                    raise sim.WorldError(f"import of a stage {stage - 1} export answered {answer.status_code}: "
                                         f"{answer.text[:200]}")
                world.replay_last()
            elif not moved and world.day == restart:
                told.append((f"the service was killed and started again on day {restart}", None, None))
                subprocess.run(["docker", "kill", name], check=True, capture_output=True)
                subprocess.run(["docker", "start", name], check=True, capture_output=True)
                dd.wait_healthy(url, container=name)
                http.reconnect()
                world.replay_last()
            world.step()
        sim.audit(world)
        return sim, quarter, world.result.loss, http.slowest

    def attempt(job):
        began, told, live = time.monotonic(), [], []
        try:
            return play(*job, told, live), time.monotonic() - began
        except Slow as error:
            return str(error), time.monotonic() - began
        except Exception as error:  # whatever a service answers is a result of the check
            text = f"{type(error).__name__}: {str(error)[:1500]}{history(error, told)}"
            if live and (type(error).__name__ != "WorldError" or re.search(r"answered 5\d\d|no response", str(error))):
                text += printed(dd.logs(live[-1], 400))
            return text, time.monotonic() - began

    seeds = [int(s) for s in os.environ.get("DF_SEEDS", "1 2 3").split()]
    jobs = [(s, 0, RESTART_DAYS[i % 3]) for i, s in enumerate(seeds)] + ([(seeds[0], 1, None)] if stage > 1 else [])
    broken, shares = 0, []
    try:
        for n in {stage - moved for _, moved, _ in jobs} | {stage}:
            images[n] = dd.build_image(repo / f"stage-{n}")
        # Side by side: one quarter of run 11's service took three and a half minutes, at 45 ms an answer.
        with ThreadPoolExecutor(len(jobs)) as pool:
            played = list(pool.map(attempt, jobs))
        for (seed, moved, _), (outcome, took) in zip(jobs, played):
            label = f"QUARTER {seed}" + (f" started on stage {stage - 1}" if moved else "")
            print(f"{label} took {took:.0f} s", file=sys.stderr)
            if isinstance(outcome, str):
                broken += 1
                print(f"{label} BROKEN: {outcome}", flush=True)
                continue
            sim, quarter, loss, slowest = outcome
            note = ""
            if not moved:  # a moved quarter is the previous stage's: its rules, not this stage's loss
                start_loss = known.get(f"{track}/{stage}/{seed}") or starting_loss(sim, quarter, stage)
                shares.append(100 * loss / start_loss)
                note = f", loss {loss} is {shares[-1]:.1f}% of the starting policy's {start_loss}"
            print(f"{label} kept every rule{note}, slowest answer {slowest:.2f} s", flush=True)
    finally:
        for name in containers:
            dd.stop(name)
        for image in images.values():
            dd.remove_image(image)
    if broken:
        return 1
    mean = sum(shares) / len(shares)
    print(f"Loss: {mean:.1f}% of the starting policy's on average, lower is better, at most {limit:g}% is accepted")
    if mean > limit:
        print("BLOCKED: every rule held, and the plans still lose too much. Plan better than the starting policy.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
