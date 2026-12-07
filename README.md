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

## Design decisions and trade-offs

- **Training in the background:** The API returns a run ID without waiting for
  training to finish. FastAPI runs the training task in the API process, which
  keeps this prototype simple. If that process stops, a running task can be
  interrupted and will not resume automatically. A production service should
  save job status and use a queue that keeps work through restarts, with
  separate workers to run jobs and retry failures.
- **Where data is stored:** Run details, model parameters, and evaluation
  results live in the API process's memory, not in persistent storage. This
  avoids extra setup, but restarting the service clears the data, and separate
  API instances would not share it. A production service should save records in
  a database and use object storage (file storage for larger items) for datasets
  or saved model files.
- **Model choice:** Training fits a simple linear model with one input. It is
  deterministic, so the same model and inputs produce the same predictions.
  Keeping it small makes the service easier to explain, but it is not meant to
  solve complex modelling problems. To reproduce real experiments, also save
  which model version, training data, and settings were used.
- **Inference:** For this fast calculation, the API returns predictions in the
  same response rather than creating a separate inference run. This keeps the
  workflow simple, but there is no inference run ID or status to check. If
  predictions took a long time or used large datasets, the API could return a
  run ID and process them in the background, like training.
- **Health checks and logs:** `/health` checks that the API can respond. There
  are no databases or other services to check yet. If those are added, a
  separate readiness check can report whether the API is ready to handle
  requests. The API writes JSON request logs with request IDs to standard
  output. A deployed service would collect those logs centrally and add
  metrics (such as request counts and response times) and tracing (following a
  request across services).

## Tests

```powershell
uv run pytest
```

## Production follow-ups

The first production steps would be saving data outside the API process and
running training jobs through a queue that can recover work after a restart.
Model monitoring (often called MLOps), infrastructure as code (automated
deployment configuration), and running multiple service instances are outside
this prototype's scope. They should be designed when the expected workload and
operational needs are clearer. The proposed AWS deployment approach is in the
[IaC spike](docs/iac-deployment.md); it is a design note, not deployed
infrastructure.
