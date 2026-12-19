# Architecture

## 1. Goals

1. Find real cloud waste with rules that can be audited.
2. Explain the waste in plain language with an LLM, without letting the LLM
   drive money or destructive actions.
3. Change nothing in AWS until an administrator approves, and record everything.
4. Run the whole product with no AWS account (demo mode) so it can be reviewed.

## 2. Context

```
                     +---------------------------+
  Browser  --------->| React SPA (Vite, TS)      |
                     | dashboard, approvals,     |
                     | reports, account setup    |
                     +-------------+-------------+
                                   | /api (JWT)
                     +-------------v-------------+
                     | FastAPI                   |
                     | routers -> services       |
                     |  auth, rbac, validation   |
                     +---+-------+-------+-------+
                         |       |       |
          +--------------+  +----+----+  +------------------+
          | PostgreSQL   |  | Celery  |  | LLM API (optional)|
          | via SQLAlch. |  | + Redis |  | OpenAI-compatible |
          +--------------+  +----+----+  +------------------+
                               |
                      scan / execute tasks
                               |
                     +---------v----------+
                     | AWS (boto3)        |
                     | read-only scanning |
                     | guarded execution  |
                     +--------------------+
```

## 3. Layers

| Layer | Path | Rule |
| --- | --- | --- |
| API | `app/api/routers/*` | HTTP contract, auth deps, status codes. No business logic. |
| Schemas | `app/schemas.py` | Pydantic v2 request/response models. Validation lives here. |
| Services | `app/services/*` | Deterministic logic: pricing, detection, forecast, execution, audit. |
| AI | `app/services/ai/*` | Prompt building, provider client, output validation. Never writes to AWS. |
| Data | `app/models/*`, `app/db/*` | SQLAlchemy 2.0 ORM, sessions, seed data. |
| Workers | `app/workers/*` | Celery tasks for scans and report jobs. Fall back to `eager` in dev. |

Dependency rule: routers depend on services, services depend on models. Services
never import routers. AI imports pricing and validation, never boto3.

## 4. Data model

```
User 1---* AuditLog
AwsAccount 1---* Resource 1---* Finding 1---1 Recommendation 1---* ActionRequest
AwsAccount 1---* BillingRecord
AwsAccount 1---* Finding
```

Key tables:

* `users` - email, bcrypt hash, role, active flag.
* `aws_accounts` - account id, region, `connection_type`
  (`demo` | `role` | `access_key`), role ARN + external id, encrypted access key
  and secret, read-only flag, last scan time, status.
* `resources` - `resource_id`, `resource_type` (`ec2` | `ebs`), region, state,
  size/type, monthly cost, utilisation (`cpu_avg`, `cpu_p95`, `network_gb`),
  age, tags, spec JSON. Unique on `(account_id, resource_id)`.
* `billing_records` - date, service, amount, synthetic flag. Unique on
  `(account_id, date, service)`.
* `findings` - `rule_id`, category, severity, monthly waste, evidence JSON,
  status.
* `recommendations` - action type, current and target config, savings,
  confidence, risk, AI provider + text, validation status and notes, workflow
  status.
* `action_requests` - requested by, decided by, decision, dry run, execution
  result, timestamps.
* `audit_logs` - actor, role, action, entity, details JSON, status, IP.

Money is stored as `Numeric(12, 2)` and handled as `Decimal` in Python to avoid
float drift.

## 5. Scan flow

1. `POST /api/accounts/{id}/scan` (admin/analyst) creates a Celery task, or runs
   inline when Celery is in eager mode.
2. The scanner picks a provider: `DemoAWSProvider` (synthetic, deterministic) or
   `Boto3Provider` (real, read-only calls with `Describe*` only).
3. The scanner normalises results to `Resource` rows and upserts them.
4. Billing sync writes `BillingRecord` rows (synthetic or Cost Explorer).
5. `waste.detect_for_account` runs each rule over fresh resources, creates
   `Finding` rows, then `recommender.build_recommendation` adds the cost plan and
   optionally the AI text.
6. Audit log entry `scan.completed` with counts.

## 6. Detection engine

Pure functions in `app/services/waste.py`. Each rule returns
`WasteFinding(rule_id, category, severity, evidence, monthly_waste, action_type,
target_config)`. Rules use only resource fields, never AI output. Savings come
from `pricing.py`:

* `monthly_instance_cost(instance_type, region)`
* `monthly_volume_cost(size_gb, volume_type, region)`
* `downsize_target(instance_type)` -> next smaller type in the same family or a
  cheaper equivalent, chosen from a price table.

Thresholds are constants at the top of the module and are also sent to the UI so
the rules are explainable: idle CPU < 5%, p95 < 25%, unattached volume, gp2,
stopped instance with volumes, previous-generation family.

## 7. AI design

```
Finding + Resource + price plan
        |
        v
 prompt.py  (facts only, JSON instructions, no credentials, resource IDs only)
        |
        v
 llm_client.py  ---> OpenAI-compatible API  ---> raw JSON text
        |  (no key / error / timeout)
        v
 heuristic.py  (deterministic template, same JSON shape)
        |
        v
 validator.py  (schema + allowlist + money + action policy)
        |
        v
 Recommendation row (ai_provider, ai_generated, validation_status, notes)
```

Supported action types: `modify`, `stop`, `snapshot_and_delete`,
`migrate_volume_type`. The validator:

* rejects unknown action types and instance types outside the price table;
* requires savings `0 < savings <= resource monthly cost * 1.05`;
* requires the action to match the rule's action;
* rejects any AI suggestion to touch a resource that is not in the account;
* caps text length and strips markdown/script content;
* marks the recommendation `rejected_by_validator` when it fails, and the UI
  shows why.

The AI has no DB write access and no boto3 client. It cannot start an execution.
`ALLOW_REAL_EXECUTION` and an admin approval are both required for any AWS call
that is not `Describe*`.

## 8. Approval and execution

```
analyst: create recommendation -> approval.requested (audit)
admin:   POST /approvals/{id}/approve | reject   (reason required for reject)
         approve sets status=approved, action_request=approved
admin:   POST /approvals/{id}/execute  {dry_run: true|false, confirmation}
         backend re-validates: approved, not expired, resource exists,
         rule still fails, confirmation for delete, ALLOW_REAL_EXECUTION
         -> executor (simulate | boto3) -> action_request status + audit
```

Execution is idempotent: an already executed request returns its stored result
with `409` on a second attempt. In demo mode, execution updates the local
resource state so the dashboard shows the saving and the resource disappears from
the waste list.

## 9. Forecasting

`forecaster.py` builds a daily series from billing records, aggregates to
monthly, fits `sklearn.linear_model.LinearRegression` on month index plus a
weekday factor when sklearn is present, and falls back to a hand-written least
squares fit otherwise. Output: next 12 monthly points with a confidence band,
plus yearly total. Deterministic and tested.

## 10. Reports

`reports.py` renders CSV (UTF-8, comma, ISO dates) and PDF (ReportLab platypus:
title, KPI block, findings table, forecast table, audit summary). Reports are
generated on demand and can be stored to S3 in the deployed stack.

## 11. Security

* bcrypt password hashing, PyJWT HS256 access tokens with expiry.
* Role checks in `deps.require_roles`; ownership checks in routers.
* Credentials encrypted with Fernet; key derived from `SECRET_KEY` with SHA-256.
* CORS allowlist from settings.
* No secrets in logs; the audit log stores action details, not credentials.
* Rate limits for auth handled at the edge in deployment; see `docs/DEPLOYMENT.md`.
* Demo mode is explicit (`account.is_demo`), and execution refuses real AWS
  changes for demo accounts.

## 12. Failure modes

| Failure | Behaviour |
| --- | --- |
| LLM key missing or API error | heuristic engine, `ai_provider=heuristic`, UI badge |
| LLM returns invalid JSON | retry-free fallback to heuristic, validation note |
| AWS API error | scan marks account `error`, audit entry, no partial deletes |
| Celery broker down | `TASK_ALWAYS_EAGER` runs the task inline |
| DB down | `/health` fails, API returns 503 |
