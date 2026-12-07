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

## Endpoints

`GET /health` returns `{"status":"ok"}` when the API process is serving requests.
It is a basic liveness check; dependency readiness checks will be added when the
service has external dependencies.

`POST /training-runs` accepts `x` and `y` arrays and returns a run ID with HTTP
202. `GET /training-runs/{run_id}` reports its lifecycle status. For example:

```powershell
$run = Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/training-runs `
  -ContentType "application/json" `
  -Body '{"x":[1,2,3],"y":[3,5,7]}'
for ($attempt = 0; $attempt -lt 50; $attempt++) {
  $runStatus = Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/training-runs/$($run.run_id)"
  if ($runStatus.status -ne "queued" -and $runStatus.status -ne "running") {
    break
  }
  Start-Sleep -Milliseconds 100
}
if ($runStatus.status -ne "completed") {
  throw "Training did not complete: $($runStatus.status)"
}
$runStatus
```

`POST /models/{model_id}/predictions` returns predictions for a completed
model:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/models/$($runStatus.model_id)/predictions" `
  -ContentType "application/json" `
  -Body '{"x":[4,5]}'
```

Evaluate the model by sending input values and their known target values. The
service returns MAE and RMSE; previous evaluations can be listed for that model:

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

Persistent storage and containerization are the next planned features.
