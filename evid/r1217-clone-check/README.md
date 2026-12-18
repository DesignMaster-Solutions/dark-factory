# Official harness check on a fresh clone (18 Dec 2026)

Before this, the [14 Dec check](../r1154-official-check/README.md) reported two problems: `stage-1/` missing and `room.json` missing.

The passing revision is `944a532f1b737cc8574318695c203f9f1f3365c7`. Its four blobs are now at the root of this repo, and the commits that wrote them are still authored by DF Builder (22) and DF setup (1). The merge that made them reachable is `b97cbba`. Stage 2 is not in this tree: that stage did not pass.

Command, kit `eaa253c`, clone of this repo with nothing else copied in:

```
python -m harness check --track exposure <fresh clone>
```

Output (exit 1):

```
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

The clone's `stage-1/` has no nested `.git`. `band whoami` on this machine returned `daemon unavailable: Connection refused`, so the room file was not downloaded. Gate 3 (`harness run`, the image build) was not run. The form is not submitted.
