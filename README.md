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

## Run with Docker

Build the image and start the container from the repository root:

```powershell
docker build -t surrogate-model-api .
docker run --rm --name surrogate-model-api -p 8000:8000 surrogate-model-api
```

The container runs as a non-root user and has a Docker health check that calls
`/health`. Open <http://127.0.0.1:8000/docs> to try the API. Stop it with
Ctrl+C.

## Endpoints

`GET /health` returns `{"status":"ok"}` when the API process is serving requests.
This is a liveness check only; it does not check dependencies. A readiness check
will be added if the service gains external dependencies. API requests are
logged as JSON to standard output with a request ID, status code, and duration.
The response includes the same ID in its `X-Request-ID` header.

### Submit and monitor training

`POST /training-runs` accepts paired `x` and `y` values and returns a run ID
with HTTP 202. Submit a run:

```powershell
$run = Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/training-runs" `
  -ContentType "application/json" `
  -Body '{"x":[1,2,3],"y":[3,5,7]}'
```

Then check the run status:

```powershell
$runStatus = Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/training-runs/$($run.run_id)"
$runStatus
```

Training is asynchronous, so repeat the status request if it is still `queued`
or `running`. Use the returned `model_id` once the status is `completed`.

### Run inference

`POST /models/{model_id}/predictions` returns predictions for a completed model:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/models/$($runStatus.model_id)/predictions" `
  -ContentType "application/json" `
  -Body '{"x":[4,5]}'
```

### Evaluate a model

Send input values and their known target values. The service returns MAE and
RMSE; previous evaluations can be listed for that model:

```powershell
$evaluation = Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/models/$($runStatus.model_id)/evaluations" `
  -ContentType "application/json" `
  -Body '{"x":[4,5],"y":[10,10]}'
$evaluation
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/models/$($runStatus.model_id)/evaluations"
```

Training currently fits a deterministic one-dimensional linear model.
Training-run records, model parameters, and evaluation history are held in
process memory, and work is scheduled with FastAPI background tasks. This is
suitable for a local prototype, not durable or multi-instance production use:
restarting the service loses state, and production work should use persistent
storage and a durable job queue.

## Tests

```powershell
uv run pytest
```

## Next steps

Persistent storage and a durable job queue are the next planned features.
