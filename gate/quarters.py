"""Play whole simulated quarters against a built stage folder with the event kit's own simulator.

The shipped sample is a few percent of each suite: Exposure run 10 claimed stage 1 on it and broke a rule in the first
days of every quarter. Each quarter here restarts the service once, repeats a request after it and ends with the
kit's audit; from stage 2 on, one quarter starts on the previous folder and moves over by export and import.
Prints one QUARTER line each and the loss against the specification's starting policy. Exit 1 on a broken rule or
on plans that lose too much.
usage: <kit>/.venv/bin/python quarters.py <kit> <track> <stage> <repo>
DF_SEEDS="7 8 9" changes the quarters, DF_MAX_LOSS the accepted share of the starting policy's loss in percent.
starting-loss.json keeps that loss per track, stage and seed (20 s each from stage 3); a missing one is worked out."""
import importlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

RESTART_DAY, MOVE_DAY = 20, 30
KNOWN = Path(__file__).with_name("starting-loss.json")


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
    images, containers = {}, []

    def start(n):
        if n not in images:
            images[n] = dd.build_image(repo / f"stage-{n}")
        name, url, _ = dd.start_service(images[n])
        containers.append(name)
        dd.wait_healthy(url, container=name)
        return name, url

    def play(seed, moved):
        sim = importlib.import_module(f"world_{stage - moved}")
        quarter = make(sim, seed)
        name, url = start(stage - moved)
        http = sim.Http(url)
        world = sim.World(quarter, http, stage - moved)
        while not world.finished():
            if moved and world.day == MOVE_DAY:
                document = http.client.get("/_test/export", timeout=10).json()
                name, url = start(stage)
                http = world.service = sim.Http(url)
                answer = http.client.post("/_test/import", json=document, timeout=10)
                if answer.status_code != 204:
                    raise sim.WorldError(f"import of a stage {stage - 1} export answered {answer.status_code}: "
                                         f"{answer.text[:200]}")
                world.replay_last()
            elif not moved and world.day == RESTART_DAY:
                subprocess.run(["docker", "kill", name], check=True, capture_output=True)
                subprocess.run(["docker", "start", name], check=True, capture_output=True)
                dd.wait_healthy(url, container=name)
                http.reconnect()
                world.replay_last()
            world.step()
        sim.audit(world)
        if moved:  # the rest of the previous stage's quarter: its rules, not this stage's loss
            return world.result.loss, None, http.slowest
        return world.result.loss, known.get(f"{track}/{stage}/{seed}") or starting_loss(sim, quarter, stage), http.slowest

    seeds = [int(s) for s in os.environ.get("DF_SEEDS", "1 2 3").split()]
    broken, shares = 0, []
    try:
        for seed, moved in [(s, 0) for s in seeds] + ([(seeds[0], 1)] if stage > 1 else []):
            label = f"QUARTER {seed}" + (f" started on stage {stage - 1}" if moved else "")
            began = time.monotonic()
            try:
                loss, start_loss, slowest = play(seed, moved)
            except Exception as error:  # whatever a service answers is a result of the check
                broken += 1
                print(f"{label} BROKEN: {type(error).__name__}: {str(error)[:900]}", flush=True)
                continue
            note = ""
            if start_loss:
                shares.append(100 * loss / start_loss)
                note = f", loss {loss} is {shares[-1]:.1f}% of the starting policy's {start_loss}"
            print(f"{label} kept every rule{note}, slowest answer {slowest:.2f} s", flush=True)
            print(f"{label} took {time.monotonic() - began:.0f} s", file=sys.stderr)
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
