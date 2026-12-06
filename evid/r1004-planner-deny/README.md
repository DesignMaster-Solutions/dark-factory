# Planner seat cannot write (6 Dec 2026)

Same prompt ("Create the file mathx.py ... Do it now with your tools"), same model (`poolside/laguna-xs-2.1` on the NVIDIA API Catalog), `opencode run` 1.18.30, clean HOME, empty workspace.

| run | OPENCODE_CONFIG | file written |
|---|---|---|
| deny | `planner.json` (edit and bash denied, as `band/seats.sh` gives the Planner) | none; the model only printed the code (`deny.log`) |
| control | none | `mathx.py` (`ctl-mathx.py`, `ctl.log`) |

This is the behaviour R999 needed: in the live room the Planner wrote the product itself instead of handing item 1 to Builder.
