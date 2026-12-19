# AI Cloud Cost Intelligence Platform

A production-style cloud cost optimization platform. It connects to AWS, scans
EC2 instances and EBS volumes, finds wasted spend with deterministic rules,
explains the findings with an LLM, forecasts spend, and runs cleanup only after
an administrator approves the action.

```
AWS connection -> Scan -> Cost analysis -> Waste detection -> AI recommendations
   -> Savings estimate -> Admin approval -> Guarded execution -> Audit log -> Dashboard
```

## Feature list

| Module | What it does |
| --- | --- |
| Auth + RBAC | JWT login, roles `admin`, `analyst`, `viewer` |
| AWS accounts | Read-only connection, IAM role assumption or demo mode, encrypted access keys at rest |
| EC2 scanning | Instances, state, type, CPU/network utilisation, tags |
| EBS scanning | Volumes, size, type, attachment, age |
| Billing | Daily service-level cost history, service breakdown, month-to-date |
| Waste detection | 6 deterministic rules (see below) |
| Savings | Price table per region and instance family, monthly + annual |
| AI | Explanation, cheaper config, spend summary, cost-spike explanation, optimization report |
| Forecast | Linear trend + seasonality, 12 months, sklearn when available |
| Approval | Admin approve/reject, reason required, dry-run by default |
| Execution | Backend re-validates every action, demo simulation, guarded boto3 calls |
| Audit | Every login, scan, recommendation decision and execution is recorded |
| Reports | CSV and PDF (ReportLab) |
| Ops | Docker Compose, Celery + Redis, Terraform, pytest suite, GitHub-style CI |

## Deterministic waste rules

| Rule | Detection | Action | Savings |
| --- | --- | --- | --- |
| `EBS_UNATTACHED` | volume state `available` | snapshot then delete | full volume cost |
| `EBS_GP2_TO_GP3` | type `gp2` | migrate to `gp3` | ~20% of volume cost |
| `EC2_IDLE` | avg CPU < 5% for 14 days | stop instance | compute + storage cost |
| `EC2_OVERSIZED` | p95 CPU < 25% for 14 days | downsize one family step | price delta |
| `EC2_STOPPED_WITH_DISK` | state `stopped` | snapshot + delete volumes | volume cost |
| `EC2_OLD_GENERATION` | previous-gen family still running | move to current gen | ~10% of instance cost |

Prices are deterministic (static table, `app/services/pricing.py`). The LLM never
computes a number and never chooses an action. It only explains and phrases the
advice. Every AI output is validated against the resource before it is stored.

## Safety model

* No AWS secret is hardcoded. Keys are encrypted with Fernet derived from `SECRET_KEY`,
  and the API never returns them. IAM role + external ID is the preferred path.
* Real scanning uses `Describe*`/`List*`/`Get*` calls only. The IAM policy in
  `infra/terraform/iam-readonly.json` allows nothing else.
* `ALLOW_REAL_EXECUTION=false` is the default. In that state execution is a
  simulation and the API says so.
* Delete actions need the confirmation text `DELETE` in the approval body.
* Every execution request is re-validated on the backend: resource still exists,
  rule still fails, request is approved, actor is admin, account is not demo-only
  for real changes.
* Idempotent results and full audit trail for each action.
* Demo mode is on by default and needs no AWS account.

## Quick start (local, no Docker)

```bash
cp .env.example .env
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed            # demo users, demo AWS account, synthetic data
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173, proxies /api to :8000
```

Demo accounts (seeded, change them in production):

| Email | Password | Role |
| --- | --- | --- |
| `admin@cloudcost.dev` | `Admin#12345` | admin |
| `analyst@cloudcost.dev` | `Analyst#12345` | analyst |
| `viewer@cloudcost.dev` | `Viewer#12345` | viewer |

## Demo mode

`DEMO_MODE=true` (default) makes the platform use a synthetic AWS account:

* 26 EC2 instances in `us-east-1`, `us-west-2`, `eu-west-1` with realistic
  utilisation, tags, generations and states.
* 34 EBS volumes, including unattached and gp2 volumes.
* 120 days of service-level billing with a weekly pattern and a cost spike.
* Scanning is instant and deterministic, so screenshots and tests are stable.

Set `DEMO_MODE=false` and connect a real account (Settings page) once you have a
read-only role.

## LLM configuration

The AI layer is provider-agnostic and uses the OpenAI chat-completions format:

```env
LLM_PROVIDER=openai          # openai | byteplus | auto
LLM_API_KEY=sk-...
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

BytePlus ModelArk works with `LLM_PROVIDER=byteplus`,
`LLM_BASE_URL=https://ark.ap-southeast.bytepluses.com/api/v3`,
`LLM_MODEL=<your endpoint id>`, `LLM_API_KEY=<ARK_API_KEY>`.

If no key is set, the platform uses the built-in deterministic `heuristic`
engine. AI text is labelled with its provider, so you always know what wrote it.
AI is never required for the core workflow.

## Tests

```bash
cd backend
pytest -q                       # unit + API tests on a throwaway SQLite DB
pytest --cov=app --cov-report=term-missing
cd frontend && npm run build    # TypeScript + production build
```

## Docker

```bash
docker compose up --build       # db, redis, api, worker, web on :3000
```

The API applies schema + seed on first start. The web app is served by nginx and
proxies `/api` to the API container.

## Deployment (AWS)

`infra/terraform` creates a VPC-free simple stack: RDS PostgreSQL, ECS Fargate
service for the API, S3 bucket for reports, and the read-only scanner IAM role.
See `docs/DEPLOYMENT.md` for the step-by-step flow and `docs/ARCHITECTURE.md`
for the design and data model.

## Layout

```
backend/     FastAPI app, services, workers, tests
frontend/    React + TypeScript + Tailwind dashboard
infra/       Terraform for AWS deployment
docs/        Architecture, safety model, deployment, API notes
```

## Limits

* Prices are a static table, not the AWS Price List API. Replace
  `pricing.py` if you need exact invoices.
* The scanner covers EC2 and EBS, as specified. The resource model is generic
  enough for RDS, EKS or S3 later.
* The SSE/Kafka-style asset inventory is out of scope. Data comes from live scans
  and the synthetic generator.
