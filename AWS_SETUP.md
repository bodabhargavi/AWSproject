# AWS setup and deployment guide

This project remains locally executable. `EVENT_MESH_ADAPTER_MODE=local` uses the existing Member 2 in-process event bus and queues plus SQLite. AWS mode is opt-in and uses Boto3 clients; this repository does not create AWS resources or contain credentials. Configure names and URLs only after creating resources in your AWS account.

## Architecture and integration points

1. `EventProducer` continues to validate the existing versioned JSON contracts. In AWS mode, the publisher adapter calls EventBridge `PutEvents` instead of the local Member 2 publisher. EventBridge rules own AWS content routing; the local routing engine remains in local mode.
2. EventBridge routes matching event envelopes to the four consumer SQS queues and, where desired, the SNS topic. `SQSQueueAdapter` implements the existing queue port for consumer handlers. A failed message is left undeleted for visibility timeout retries and the queue redrive policy.
3. The four existing consumers continue to run. `NotificationConsumer` optionally publishes its payment failure notification through SNS.
4. Event envelopes are mirrored to the configured DynamoDB table by `DynamoDBMirroredRepository`. SQLite continues storing application users, processing attempt logs, idempotency keys, validation history, replay history, and the local DLQ record. The DynamoDB mirror is not a migration of that operational history.
5. EC2 hosts the FastAPI process. IAM authorizes the process to access AWS; application Producer, Consumer, and Administrator roles remain in the application's user database.

## DynamoDB table

The current adapter expects one pre-created table with a string partition key named `eventId`. It writes these attributes: `eventId`, `eventType`, `schemaVersion`, `source`, `timestamp`, and serialized `payload`. `eventId` is unique and supports event lookup. The adapter currently mirrors event envelopes; processing status, replay and validation logs remain in SQLite. No GSI or sort key is required by the current implemented DynamoDB access pattern. Do not create extra indexes unless later query requirements need them.

## EventBridge, SNS, and SQS resources

Configure an existing custom EventBridge bus and set `EVENT_MESH_EVENT_BUS_NAME`. The app sends the unchanged event envelope in the EventBridge `detail` field and uses configured `source` and `detail-type` values. Create rules on that bus that match the `detail.eventType` value and target the related queue:

| Event type | Target |
| --- | --- |
| `OrderCreated` | `order_processing_queue` |
| `PaymentCompleted` | `delivery_queue` |
| `PaymentFailed` | `notification_queue` |
| `OrderCancelled` | `cancellation_queue` |

Each queue should have a visibility timeout longer than normal processing time and a redrive policy pointing to its pre-created DLQ. Choose `maxReceiveCount` consistently with the consumer retry limit (three attempts by default). EventBridge needs a resource policy on each SQS queue that permits `events.amazonaws.com` to send messages from your bus/rule. For SNS notification distribution, create an SNS topic, set `EVENT_MESH_SNS_TOPIC_ARN`, and configure only the subscriptions you intend. If EventBridge also targets SNS, grant EventBridge topic publish permission. The application's optional consumer notification uses `sns:Publish` directly.

Set `EVENT_MESH_SQS_QUEUE_URLS` to a JSON object mapping all four exact queue names above to their existing queue URLs. AWS mode requires the bus, all four queue URLs, DynamoDB table, SNS topic, and region; missing configuration stops startup. Do not put AWS access keys in this value.

## IAM and credentials

Attach a least-privilege instance role to EC2. The application role needs, scoped to the specific resource ARNs:

- `events:PutEvents` on the configured event bus.
- `sqs:ReceiveMessage`, `sqs:DeleteMessage`, and `sqs:GetQueueAttributes` on the four consumer queues.
- `dynamodb:PutItem` on the configured event table.
- `sns:Publish` on the configured topic only if SNS consumer notification is enabled.

EventBridge service permissions for SQS/SNS targets are resource policies on those targets, separate from the EC2 instance role. The application does not call IAM APIs and does not need IAM write permissions. Do not attach `AdministratorAccess` or place access keys in source code. On EC2, use the instance profile and the standard Boto3 credential provider chain.

## Environment configuration

Copy `.env.example` to a private local environment file or export variables in the process environment. `.env` loading is not implicit; use your shell/service manager to load it. `EVENT_MESH_AUTH_SECRET` must be a long random value outside a personal local development run. Set `EVENT_MESH_ADAPTER_MODE=aws`, `AWS_REGION`, bus name, SQS URL map, and (when enabled) table/topic identifiers. In local mode, leave adapter mode as `local`; no AWS region or credentials are needed. Never commit `.env` or AWS credentials.

## Local setup and testing

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:EVENT_MESH_ADAPTER_MODE = "local"
$env:EVENT_MESH_AUTH_SECRET = "use-a-private-random-value-here"
python -m backend.auth.bootstrap
uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```

Public registration creates Producer accounts only. The first Administrator is created with `python -m backend.auth.bootstrap` after setting `EVENT_MESH_ADMIN_EMAIL`, `EVENT_MESH_ADMIN_PASSWORD` (at least 12 characters), and `EVENT_MESH_AUTH_SECRET`. Administrators create Consumer accounts at `/api/admin/users` and assign exactly one registered consumer. The browser provides the sign-in form and role-filtered navigation; backend authorization remains authoritative.

Run the suite with `python -m pytest -q`. AWS adapter tests use fake clients; they do not contact AWS. To test AWS for real, configure pre-created resources and credentials through an EC2 role or the normal Boto3 provider chain, set adapter mode to `aws`, start the app, then verify event publish, one matching queue delivery, consumer processing, DynamoDB item, and SNS notification if enabled. Those checks incur AWS usage and are not run automatically by this project.

## EC2 deployment outline

1. Launch a supported Linux EC2 instance in the selected region and attach the least-privilege instance role above.
2. Restrict the security group inbound rule to the actual trusted ingress (for example, an existing load balancer or an explicitly limited administrator network). Do not expose the development server publicly. Allow outbound HTTPS to AWS service endpoints.
3. Install the project's supported Python version and `requirements.txt`; transfer the project securely.
4. Configure environment variables in a protected systemd environment file, including adapter mode, region, resource identifiers, and auth secret. Do not place secrets in a baked image or repository.
5. Create the initial Administrator using the bootstrap command in a controlled session. Run the app under a dedicated unprivileged OS account and a process manager; bind behind a TLS-terminating reverse proxy or load balancer.
6. Keep SQLite on persistent storage with backups. The current AWS adapter does not move user accounts or operational processing logs to DynamoDB. Use one application instance unless the SQLite file is replaced with a shared persistence design in a separately reviewed change.
7. Verify `/api/health` reports `aws` and exercise the integration against the configured resources. No EC2 deployment or AWS resource creation has been performed by this change.

## Troubleshooting

- `AWS_REGION is required`: set `AWS_REGION` (or `AWS_DEFAULT_REGION`).
- Missing bus or queue URL configuration: set `EVENT_MESH_EVENT_BUS_NAME` and a valid JSON `EVENT_MESH_SQS_QUEUE_URLS` mapping.
- `AccessDenied`: check the instance role policy and target resource policy; EventBridge-to-SQS/SNS permissions are separate from Boto3 caller permissions.
- EventBridge publish failure: inspect the API response/server logs and the configured bus name, region, event bus policy, and rule patterns.
- Messages retry repeatedly: check the consumer handler and schema, visibility timeout, and SQS redrive policy/DLQ. A processing record is also written to SQLite.
- Missing DynamoDB archive: verify table name, `eventId` string partition key, region, and `dynamodb:PutItem` permission.
- Missing SNS notification: verify topic ARN, optional SNS configuration, subscription confirmation, and `sns:Publish` permission.
- Login failures after restart: keep `EVENT_MESH_AUTH_SECRET` stable; changing it invalidates signed sessions, while account password hashes remain stored in SQLite.
