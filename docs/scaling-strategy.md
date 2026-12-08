# Scaling for a growing user base: discussion notes

## Purpose and scope

The brief asks how the service could scale as the user base grows, but gives no
traffic, job-size, or latency targets. This spike describes a measured,
incremental approach rather than promising a particular capacity. It focuses on
the selected growth pressures: more training work, larger datasets, and
multiple tenants.

This complements the [IaC spike](./iac-deployment.md), which proposes AWS
components, and the [MLOps monitoring spike](./mlops-monitoring.md), which
describes operational and model-health signals. It does not propose
implementing a production platform now.

## What limits the current prototype

- Training runs as FastAPI background tasks in the API process. A process
  restart can interrupt work, and multiple API replicas would not share job
  execution.
- Run, model, evaluation, and inference records are held by an in-memory store.
  Each process would have its own state, so horizontal API scaling is not safe
  until state is moved to shared durable storage.
- There is no authentication or tenant ownership model. Per-tenant quotas and
  data isolation require identity and authorization to be designed first.
- The service has no direct-to-S3 dataset upload or durable worker queue yet.

The target design therefore starts with the existing IaC direction: ECS
Fargate for the API and worker, SQS for jobs, RDS PostgreSQL for application
state, and S3 for larger datasets and model artifacts.

## Scaling architecture

![Proposed scaling architecture](./diagrams/scaling-architecture.svg)

[Editable Mermaid source](./diagrams/scaling-architecture.mmd)

The API and worker scale independently. RDS remains a shared dependency, so
adding more tasks is useful only while the database and downstream services can
support the resulting load.

## Scaling strategies

| Area | Proposed approach | Guardrails and evidence |
|---|---|---|
| **API** | Keep the API stateless and scale ECS tasks horizontally based on request load, latency, and CPU/memory utilization. Configure minimum and maximum task counts. | Replace in-memory state before adding replicas. Set scaling targets from representative load tests and observed baselines. |
| **Training workers** | Let SQS buffer bursts and scale the Fargate worker service using queue backlog and the age of the oldest message. | Bound worker count and per-tenant concurrency to control cost and avoid saturating RDS or S3. Keep jobs idempotent because retries can deliver work more than once. |
| **Large inputs** | Issue a scoped, short-lived pre-signed S3 upload URL. After upload, queue a small message containing the tenant and object reference rather than the dataset itself. | Validate that the object belongs to the caller, has an expected size and format, and is in an allowed location. Define object retention and cleanup. |
| **Multiple tenants** | Start with shared API, queue, database, and worker services, with tenant identity derived from authenticated credentials. Apply per-tenant request/rate limits and training quotas. | Enforce ownership on every run, model, dataset, and artifact lookup. Prevent a single tenant from consuming all worker capacity; measure fairness as well as overall throughput. Authentication and tenant isolation are not in the prototype. |
| **Database** | Treat RDS as a likely shared bottleneck. Measure connection counts, query latency, and read/write load; add suitable indexes and connection pooling before increasing database size. | Scale the primary vertically when measurements justify it. Add read replicas only for proven read-heavy traffic, and account for replication lag. Defer sharding until a single database is demonstrably insufficient. |

### Large-dataset and tenant flow

![Tenant-aware training and dataset flow](./diagrams/tenant-workload-flow.svg)

[Editable Mermaid source](./diagrams/tenant-workload-flow.mmd)

The client uploads large datasets directly to S3 using the pre-signed URL, then
submits a training request that references the uploaded object. The API checks
tenant ownership and quotas before enqueuing the job. Workers retrieve the
referenced object and update shared run state. The diagram is a target workflow;
the current API does not yet support this upload flow.

## How to decide when to scale

Use load tests with a representative mix of training submissions, status
polling, payload sizes, and evaluation/inference requests. Observe:

- API request rate, p95/p99 latency, errors, and task CPU/memory.
- SQS backlog and oldest-message age, worker duration, failures, and
  concurrency.
- RDS connection pressure, query latency, CPU, and read/write load.
- Per-tenant quota use, queue wait, and fairness, alongside infrastructure cost.

Use the [MLOps spike](./mlops-monitoring.md) for telemetry and alerting. Set
thresholds from expected workload and a measured baseline.

## Possible order

1. Replace process-local state and background work with shared durable storage
   and a queue-backed worker before running multiple API replicas.
2. Add horizontal API scaling and independently bounded worker scaling; load
   test the request and job mix.
3. Use S3-backed uploads as datasets grow and introduce authenticated tenant
   identity, ownership checks, and quotas before serving multiple tenants.
4. Optimize and scale RDS based on measurements; consider replicas or more
   substantial data partitioning only when the observed workload warrants them.

## Trade-offs and open questions

- Horizontal scaling improves capacity only for the tier that is constrained;
  it does not fix a saturated database or an inefficient query.
- Queue-based scaling absorbs bursts but adds queue wait, retry, duplicate-job,
  and visibility-timeout decisions.
- Per-tenant quotas improve fairness but require an authentication model and
  clear policies for rejecting or delaying work.
- Pre-signed S3 uploads reduce API bandwidth and keep queue messages small, but
  require scoped access, validation, and object-retention rules.
- The right task counts, queue-age target, quotas, and database size depend on
  user expectations, job duration, payload sizes, and budget. Measure before
  setting them.

## References for follow-up

- [Amazon ECS service auto scaling](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-auto-scaling.html)
- [CloudWatch metrics for Amazon SQS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html)
- [Uploading objects with pre-signed S3 URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)
- [Amazon RDS read replicas](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.html)
