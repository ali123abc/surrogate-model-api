# MLOps monitoring: discussion notes

## Purpose and scope

This spike sketches how I would monitor an internal model-serving service. It
focuses on service health, training-job health, and model health. It is a
discussion proposal, not an implementation plan for a complete MLOps platform:
model registries, automated promotion, and automatic retraining are out of
scope.

The target architecture follows the AWS direction in the
[IaC spike](./iac-deployment.md): ECS Fargate for the API and worker, SQS for
training jobs, RDS PostgreSQL for application records, S3 for datasets and model
artifacts, CloudWatch for logs and metrics, and X-Ray for traces.

## What exists today

- The API emits structured request logs and exposes liveness and readiness
  endpoints, but it does not yet publish service metrics or traces.
- Training uses FastAPI background tasks and an in-memory store. There is no
  durable queue, separate worker, or job monitoring across process restarts.
- Model records include training provenance such as a data fingerprint and
  sample count, but not a feature-distribution baseline.
- Inference records currently contain raw inputs and predictions. They are
  held in memory and can be retrieved through the API.
- Evaluation records contain MAE, RMSE, a sample count, and an evaluation-data
  fingerprint. They are also held in memory; there is no versioned holdout
  dataset or durable evaluation history.

The diagrams below show a possible target state, not current application
behavior.

## Proposed monitoring workflow

![Proposed AWS monitoring workflow](./diagrams/monitoring-architecture.svg)

[Editable Mermaid source](./diagrams/monitoring-architecture.mmd)

Keep detailed application records in RDS and artifacts or versioned datasets in
S3. Use CloudWatch for operational telemetry and alarms, rather than as the
source of truth for every model evaluation record.

## Three monitoring layers

| Layer | Signals to monitor | Initial response |
|---|---|---|
| **Service** | Request rate, 5xx rate, and p95/p99 latency by endpoint. Keep 4xx rates visible for trends. Use request IDs in logs and X-Ray traces to investigate a slow or failed request. | Dashboard the baseline first. Once service objectives are agreed, alert on sustained error or latency breaches; investigate unusual 4xx trends without automatically paging on every client error. |
| **Jobs** | SQS queue depth and age of the oldest message; worker duration, completion/failure counts, retries, and dead-letter-queue activity. Include the run ID in logs and traces so a job can be followed across components. | Alert when queue age or run duration exceeds the expected job time, or when failures and dead-letter messages rise. Set thresholds from the job expectation and observed workload rather than choosing an arbitrary universal number. |
| **Model** | Input-distribution changes by model version, plus offline MAE/RMSE evaluation results tied to an evaluation dataset version. | Treat drift as an investigation signal. Alert a human for sustained drift after a minimum sample count, or when comparable evaluations breach a use-case threshold. Do not automatically retrain. |

### Model-health workflow

![Model-health monitoring and evaluation workflow](./diagrams/model-health-workflow.svg)

[Editable Mermaid source](./diagrams/model-health-workflow.mmd)

For the current one-feature numeric model, the stored baseline and windowed
inference summaries could be compact distribution summaries such as histogram
buckets or quantiles. The exact drift statistic and minimum sample count should
be chosen after understanding the traffic volume and data distribution.

Input drift is not the same as a drop in model quality. A change in the input
distribution can prompt investigation, but without ground-truth labels it does
not show that predictions are wrong. Track quality through offline evaluation
on a controlled, versioned holdout dataset. Store the dataset version or
fingerprint with each result so comparisons are meaningful. Agree on acceptable
MAE/RMSE thresholds with the people who use the predictions; there is no
universal threshold that makes sense for every use case.

## Privacy, retention, and alerting

- Monitoring telemetry should contain aggregate input summaries, not raw
  inference values. Avoid placing inputs, predictions, or other sensitive
  payloads in logs.
- The current API separately stores raw per-inference records. In a production
  design, retain those records only when their provenance or audit value
  justifies it, with access controls and a defined retention period.
- Keep model and dataset identifiers available for investigation, but avoid
  unbounded metric dimensions such as a unique request ID. Use logs or RDS for
  high-detail records and bounded dimensions for CloudWatch metrics.
- Each alert should have an owner and a short runbook: what signal fired, how to
  find the related request or run, and what action is expected. Drift alerts
  and evaluation regressions go to human review; they do not trigger automatic
  rollback or retraining in this proposal.

## Possible order of work

1. Ship the existing JSON request logs to CloudWatch; add service metrics,
   dashboards, and X-Ray traces. Measure a baseline before setting SLOs.
2. When training moves to SQS and a separate worker, add queue and worker
   metrics, run-ID correlation, and alerts for delayed or failed jobs.
3. Persist model feature baselines and evaluation history. Add aggregate
   distribution monitoring and human-reviewed alerts once versioned data and
   expected thresholds are agreed.

This order avoids building model-monitoring automation before the service has
durable job state, reproducible evaluation data, and enough traffic to set
useful thresholds.

## References for follow-up

- [Amazon CloudWatch](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/WhatIsCloudWatch.html)
- [CloudWatch metrics for Amazon SQS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html)
- [AWS X-Ray](https://docs.aws.amazon.com/xray/latest/devguide/aws-xray.html)
