# Run the factory with your own BAND team

The Exposure run in [FACTORY.md](../FACTORY.md#run-all-stages) used the author's local Clauditor vault. The launcher now also accepts a private file. This option came after run 15. It leaves the submitted room, service, models and mandates unchanged.

## Try the configuration offline

From the repository root, run the following with uv, Python 3.13, zsh and python3 on PATH.

```sh
uv run --project band --frozen python -m unittest discover -s band -p test_portable_setup.py -v
```

The tests supply temporary identities and read the generated configuration with the BAND SDK. They do not contact BAND or a model. The test for the original vault path uses a stub.

## Connect your team

1. In BAND, provision three agents named **DF Planner**, **DF Builder** and **DF Checker**. Use each agent's own ID and API key. The person dispatching the job needs a separate REST key from BAND settings.
2. Save the following structure in a new private file outside the factory, event kit and job directories. Replace every example value. Use a file readable only by its owner. Set the absolute path in `DF_BAND_CONFIG` and provide `NVIDIA_API_KEY` through your environment. Keep secrets out of source control and shell history.

```json
{
  "poster":  {"api_key": "PERSON_KEY"},
  "planner": {"agent_id": "PLANNER_ID", "api_key": "PLANNER_KEY"},
  "builder": {"agent_id": "BUILDER_ID", "api_key": "BUILDER_KEY"},
  "checker": {"agent_id": "CHECKER_ID", "api_key": "CHECKER_KEY"}
}
```

```sh
export DF_BAND_CONFIG="$HOME/.config/dark-factory/team.json"
chmod 600 "$DF_BAND_CONFIG"
zsh band/new_run.sh --check
```

The check validates the file, distinct IDs and keys, and presence of the model key. It cannot verify account access, quota or model availability. An invalid file stops launch. Leaving the variable unset selects the original Clauditor integration.

## Start a fresh job

Use a trusted, isolated host with Git, Docker, curl, GNU timeout, uv and OpenCode. Allow ports 4096 through 4098 and 18080 locally. The runner starts a privileged Docker daemon and runs the event harness on the host. Prepare the [event kit](https://github.com/band-ai/starfield-buildathon-2026/tree/eaa253c6a54a2c5bb65bc094519f5508f76f1979) separately with its Python environment in `.venv`. See the [seat assignments](../FACTORY.md#crew) and [review procedure](../FACTORY.md#what-counts-as-an-independent-check).

The following starts a real room and uses model quota. Set `DF_KIT` to the absolute kit path. Choose a new job directory under an existing parent outside the source trees.

```sh
DF_TRACK=exposure zsh band/new_run.sh /tmp/my-new-factory-job
sh evid/watch-run.sh /tmp/my-new-factory-job
```

The first command prints the run directory and detaches. The second checks progress. Inspect the stage results before interpreting a completed run as a pass.
