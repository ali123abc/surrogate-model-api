# Surrogate Model API

A Python REST API for training, evaluating, and serving surrogate models. This
project is being built as a small, explainable service with a focus on
reproducibility and reliability.

## Development setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if it is
not already available, then run these commands from the repository root:

```powershell
uv sync --extra dev
```

`uv sync` creates `.venv` and installs the dependencies from `uv.lock`.
`uv run` runs commands in that environment, so activating it manually is not
required.

Run the API locally:

```powershell
uv run uvicorn surrogate_model_api.main:app --reload
```

The interactive API documentation is available at <http://127.0.0.1:8000/docs>.

## Current endpoint

`GET /health` returns `{"status":"ok"}` when the API process is serving requests.
It is a basic liveness check; dependency readiness checks will be added when the
service has external dependencies.

## Tests

```powershell
uv run pytest
```

## Planned implementation

The next steps are asynchronous training runs with status tracking, model
evaluation, reproducible inference, and then containerization. The initial
prototype will use lightweight local persistence and an in-process worker; its
limitations and production alternatives will be documented as those features
are added.
