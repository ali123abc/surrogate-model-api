# AWS IaC spike: discussion notes

## My current direction

I would use the AWS CDK in TypeScript because I have recent experience with it
and it makes infrastructure changes repeatable. My first deployment would be
an internal development service:

![Proposed internal AWS architecture](./diagrams/iac-architecture.svg)

[Editable Mermaid source](./diagrams/iac-architecture.mmd)

The VPC boundary is shown at a high level; subnet placement and private
connectivity to AWS-managed services still need design decisions.

- **ECS Fargate:** Run the API and a separate worker without managing EC2
  hosts. Fargate suits potentially long-running training jobs.
- **SQS:** Use a queue for training work. SNS could be considered later if the
  same event needs to reach multiple subscribers.
- **RDS PostgreSQL:** Store run status, evaluation history, and model metadata.
- **S3:** Store trained model files; record their location and version with the
  model metadata. Larger input datasets could also be stored here.
- **CloudWatch and X-Ray:** Use CloudWatch for logs and metrics, and X-Ray for
  request traces across services.
- **Security:** Keep the service internal, use scoped IAM task roles, and store
  secrets in SSM Parameter Store.
- **Deployment:** The current CI builds an image but does not publish or
  deploy it. I would initially publish to ECR and deploy manually.

## Training job flow

![Proposed training job flow](./diagrams/training-job-flow.svg)

[Editable Mermaid source](./diagrams/training-job-flow.mmd)

The job message could contain a small dataset or an S3 reference for larger
inputs; that choice depends on expected payload sizes and security requirements.
Writing a queued run to RDS and publishing its message to SQS are separate
operations, so the failure case between them needs a deliberate solution, such
as an outbox or reconciliation process.

## Questions I would explore

- How should the worker receive training data: in a small SQS message or as an
  S3 reference for larger datasets?
- How will retries work if SQS delivers a job more than once? What visibility
  timeout and dead-letter policy fit the expected job duration?
- What happens if saving a run to RDS succeeds but sending its SQS message
  fails? Is a transactional outbox warranted for the required reliability?
- Is an internal load balancer the right VPN entry point, and what caller
  authentication is required?
- Which signals should alert someone? I would start with API 5xx rate and
  latency, queue age, worker failures, and dead-letter queue activity. I would
  monitor 4xx rates for trends.
- What are the expected job sizes and throughput? Those affect Fargate sizing,
  RDS availability, network costs, artifact retention, and scaling decisions.

## Possible order

1. Deploy the existing container to a small internal development environment
   and confirm connectivity, health checks, and logging. Its in-memory state
   means this is not production-ready.
2. Move job and evaluation state to PostgreSQL, training work to SQS and an ECS
   worker, and model artifacts to S3. Add retry and duplicate-job handling.
3. Improve backups and failure monitoring, then scale API tasks and workers
   independently based on observed workload and cost.

## References for follow-up

- [AWS CDK with TypeScript](https://docs.aws.amazon.com/cdk/v2/guide/work-with-cdk-typescript.html)
- [AWS Fargate for Amazon ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html)
- [Amazon SQS dead-letter queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)
- [Amazon RDS access in a VPC](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_VPC.Scenarios.html)
- [SSM Parameter Store SecureString encryption](https://docs.aws.amazon.com/systems-manager/latest/userguide/secure-string-parameter-kms-encryption.html)
- [AWS X-Ray](https://docs.aws.amazon.com/xray/latest/devguide/aws-xray.html)
