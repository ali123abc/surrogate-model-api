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
`/health/live`. Open <http://127.0.0.1:8000/docs> to try the API. Stop it with
Ctrl+C.

## Endpoints

`GET /health/live` checks that the API process can respond, and
`GET /health/ready` indicates that it is ready to receive traffic. They return
the same status today because the service has no external dependencies; `/health`
remains as a compatibility alias for liveness. Responses include the application
version and process uptime. These endpoints are for health checks, not job
monitoring: production monitoring should track job age and failures separately.
API requests are logged as JSON to standard output with a request ID, status
code, and duration. The response includes the same ID in its `X-Request-ID`
header.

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
The model has its own ID, distinct from the training run ID. Inspect its
parameters and training provenance (including the package version and training
data fingerprint) with:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/models/$($runStatus.model_id)"
```

### Run inference

`POST /models/{model_id}/predictions` returns predictions and an inference run
ID. The run records its inputs and their hash, the predictions and their hash,
and the model ID. Retrieve that record later with
`GET /inference-runs/{inference_run_id}`. The record includes the submitted
input values, so use sample data only with this unauthenticated prototype.
Records are held in memory and are lost when the service restarts.

```powershell
$inference = Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/models/$($runStatus.model_id)/predictions" `
  -ContentType "application/json" `
  -Body '{"x":[4,5]}'
$inference

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/inference-runs/$($inference.inference_run_id)"
```

### Evaluate a model

Send input values and their known target values. The service returns MAE and
RMSE plus a fingerprint and sample count for the evaluation data; previous
evaluations can be listed for that model:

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
- **Where data is stored:** Run details, model parameters, inference records,
  and evaluation results live in the API process's memory, not in persistent
  storage. This avoids extra setup, but restarting the service clears the data,
  and separate API instances would not share it. A production service should
  save records in a database and use object storage (file storage for larger
  items) for datasets or saved model files, with appropriate access controls
  and retention.
- **Storage boundary:** Routes use a shared store interface rather than
  accessing data dictionaries directly. The current in-memory implementation
  keeps the prototype simple, and tests inject a fresh store for each test.
  A database implementation could provide the same operations later; this
  interface alone does not make the data persistent.
- **Provenance:** Each trained model has a distinct ID and records its training
  run, algorithm, parameters, training-data hash and sample count, package
  version, and creation time. The package version identifies the release, not
  the exact source commit. Evaluation records include a hash and sample count
  for the evaluation data. Inference records include their input values,
  predictions, hashes, model ID, and a retrievable inference-run ID. The hashes
  let a caller verify data they already have; they do not recover the original
  training or evaluation data. All these records remain in memory and are lost
  on restart.
- **Model choice:** Training fits a simple linear model with one input. It is
  deterministic, so the same model and inputs produce the same predictions.
  Keeping it small makes the service easier to explain, but it is not meant to
  solve complex modelling problems. To reproduce real experiments, also save
  which model version, training data, and settings were used.
- **Inference:** For this fast calculation, the API returns predictions in the
  same response as a recorded inference-run ID. This provides a record without
  making this fast operation asynchronous. If predictions took a long time or
  used large datasets, the API could return a run ID first and process them in
  the background, like training.
- **Health checks and logs:** `/health/live` checks that the process can respond;
  `/health/ready` currently returns the same status because there are no
  external dependencies. `/health` remains a compatibility alias for liveness.
  Responses include version and uptime. The API writes JSON request logs with
  request IDs to standard output. A deployed service would collect those logs
  centrally and add metrics (such as request counts and response times) and
  tracing (following a request across services).

## Tests

```powershell
uv run pytest
```

## Production follow-ups

The first production steps would be saving data outside the API process and
running training jobs through a queue that can recover work after a restart.
Model monitoring (often called MLOps), infrastructure as code (automated
deployment configuration), and running multiple service instances are outside
this prototype's implementation scope. Discussion notes describe the proposed
[AWS deployment](docs/iac-deployment.md),
[MLOps monitoring](docs/mlops-monitoring.md), and
[scaling strategy](docs/scaling-strategy.md). These are research spikes, not
implemented production infrastructure.
