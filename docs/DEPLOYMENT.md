# Deployment

## 1. Local with Docker Compose

Requirements: Docker 24+, Docker Compose v2.

```bash
cp .env.example .env
# change SECRET_KEY and POSTGRES_PASSWORD in .env
docker compose up --build
```

| Service | URL | Notes |
| --- | --- | --- |
| Web | http://localhost:3000 | nginx serves the SPA and proxies `/api` |
| API | http://localhost:8000/docs | FastAPI + OpenAPI |
| Health | http://localhost:8000/health | checks the database |

The API container runs `python -m app.seed` on start, so demo users, the demo
account and one approved example action exist immediately. Set
`ALLOW_REAL_EXECUTION=false` (the default) unless you intend to let the executor
call AWS.

The worker container runs Celery with Redis. It is optional for the demo; the API
tells Celery to run tasks inline when `CELERY_TASK_ALWAYS_EAGER=true`.

To change the LLM provider, set `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` in
`.env` before `docker compose up`. Without a key the platform uses the built-in
heuristic engine; no feature breaks.

### Build the images for a registry

```bash
docker build -t $REGISTRY/cloud-cost-intel-api:1.0.0 ./backend
docker build -t $REGISTRY/cloud-cost-intel-web:1.0.0 ./frontend
docker push $REGISTRY/cloud-cost-intel-api:1.0.0
```

## 2. AWS with Terraform

`infra/terraform` creates:

* default VPC lookup, security groups for ALB, ECS and RDS
* RDS PostgreSQL 16 (encrypted, Multi-AZ in `production`)
* Secrets Manager entries for `DATABASE_URL` and `SECRET_KEY`
* ECR repository, ECS Fargate cluster, task definition, service
* Application Load Balancer with a `/health` target group check
* S3 bucket for reports (versioned, encrypted, private, 1-year lifecycle)
* Read-only scanner role with `iam-readonly.json`

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars     # edit it
terraform init
terraform plan
terraform apply
```

Then:

```bash
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account>.dkr.ecr.us-east-1.amazonaws.com
docker build -t <ecr_repo_url>:latest ./backend
docker push <ecr_repo_url>:latest
aws ecs update-service --cluster cloud-cost-intel --service cloud-cost-intel-api --force-new-deployment
```

`terraform output api_url` gives the load balancer URL. The service pulls the
image on the next deployment. Set `container_image` in `terraform.tfvars`, or let
the task use the ECR `latest` tag.

### Production hardening checklist

* Set `allowed_cidrs` to your office or VPN, not `0.0.0.0/0`.
* Set `enable_deletion_protection = true`.
* Add an HTTPS listener and ACM certificate to the ALB; redirect port 80.
* Put the frontend on CloudFront or S3 static hosting, or add the nginx container
  to the same ALB as a second target group.
* Configure `LLM_API_KEY` as a Secrets Manager entry and add it to the task
  definition `secrets` list. Never bake it into the image.
* Add the `sts:ExternalId` condition to the scanner role trust policy and set the
  same external id on the account connection.
* Keep `ALLOW_REAL_EXECUTION=false` until you have tested the approval flow and
  the audit trail in your environment.
* Enable CloudTrail and export the platform's own audit table to a log archive.
* Use a unique `SECRET_KEY` per environment. Rotating it invalidates tokens and
  makes stored cloud credentials unreadable, so re-enter keys after rotation.

## 2b. Render (managed, fastest public link)

The repository has a `render.yaml` blueprint: API web service, static frontend
and a managed PostgreSQL database.

1. Push the repository to GitHub or GitLab.
2. In Render: **New + > Blueprint**, pick the repo, apply.
3. When Render asks, set these values:
   * `cloud-cost-intel-web` → `VITE_API_BASE_URL` = `https://<api-service>.onrender.com/api`
   * `cloud-cost-intel-api` → `CORS_ORIGINS` = `https://<web-service>.onrender.com`
   * `LLM_API_KEY` (optional) — leave empty to use the rule-based engine.
4. Wait for both services to go live. Open the web URL and sign in.

Notes:

* `DATABASE_URL` from Render is a plain `postgresql://` URL. The app converts it to
  the `psycopg2` driver automatically.
* Free instances sleep after 15 minutes without traffic, so the first request is slow.
* Free PostgreSQL expires after 30 days. Use a paid plan for anything long-lived.
* Startup creates the tables and the seed users. Open **Resources** and run a scan
  to fill the demo account with synthetic data.
* Celery and Redis are not in the blueprint. Task dispatch runs inline because
  `CELERY_TASK_ALWAYS_EAGER=true`.
* No shell command is needed. To change the seed passwords, edit them in the API's
  environment (`SEED_ADMIN_PASSWORD`, `SEED_ANALYST_PASSWORD`, `SEED_VIEWER_PASSWORD`)
  before the first start, or delete the demo users from the database.

## 3. CI pipeline

A minimal pipeline that matches this repository:

```yaml
# .github/workflows/ci.yml
jobs:
  backend:
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r backend/requirements.txt
      - run: cd backend && pytest -q
  frontend:
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "20" }
      - run: cd frontend && npm ci && npm run build
```

## 4. Database changes

The app uses SQLAlchemy `create_all` on first start, which is enough for this
project. For a long-lived production database, add Alembic:

```bash
pip install alembic
alembic init migrations
alembic revision --autogenerate -m "initial"
alembic upgrade head
```

Run migrations as a separate ECS task before rolling out the new API image.

## 5. Backups and retention

* RDS automated backups: 7 days by default in `database.tf`.
* Audit logs live in the `audit_logs` table. Ship them to CloudWatch Logs or S3
  with a scheduled export if you need retention beyond the database policy.
* Generated PDF/CSV reports are downloaded on demand and not persisted by the API.
  The S3 bucket is ready if you add storage later.

## 6. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| API returns 503 / health fails | database URL wrong or RDS not reachable | check `DATABASE_URL` secret and security groups |
| `/health` ok but UI empty | no account yet | add an account (admin) and run a scan |
| Scan fails with credentials error | role trust or key revoked | check the role ARN, external id and trust policy |
| AI panel says rule-based | no `LLM_API_KEY` or provider error | set the key; the app keeps working either way |
| Execute returns 403 | `ALLOW_REAL_EXECUTION=false` or account is read-only | keep dry-run, or enable execution deliberately |
