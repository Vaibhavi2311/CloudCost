# API reference

Base path: `/api`. Auth: `Authorization: Bearer <jwt>` on every route except
`/api/auth/login`, `/api/meta`, `/health` and `/`.

## Auth

| Method | Path | Role | Purpose |
| --- | --- | --- | --- |
| POST | `/auth/login` | public | email + password → token and user |
| GET | `/auth/me` | any | current user |
| GET | `/auth/users` | admin | list users |
| POST | `/auth/users` | admin | create user (`role` = admin, analyst, viewer) |
| POST | `/auth/change-password` | any | change own password |
| GET | `/auth/audit-login` | admin | recent login events |

## Accounts and scanning

| Method | Path | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/accounts` | any | list connections, never secrets |
| POST | `/accounts` | admin | add demo, role or key connection |
| GET | `/accounts/{id}` | any | one account |
| DELETE | `/accounts/{id}` | admin | remove the connection and its data |
| POST | `/accounts/{id}/scan` | admin, analyst | read-only scan, detection, AI text |
| GET | `/accounts/{id}/summary` | any | counts and pending approvals |

Example scan response:

```json
{
  "account_id": 1,
  "provider": "demo",
  "ec2_scanned": 26,
  "ebs_scanned": 34,
  "findings_created": 24,
  "findings_resolved": 0,
  "recommendations": 24,
  "billing_rows": 960,
  "warnings": ["Demo mode: data is synthetic and no AWS API was called."],
  "scanned_at": "2026-12-09T12:00:00+00:00"
}
```

## Inventory and analytics

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/resources?account_id&resource_type&state&search&page&page_size` | paged inventory |
| GET | `/resources/{id}` | resource with findings and recommendations |
| GET | `/dashboard/overview?account_id` | KPIs, series, services, forecast, activity |
| GET | `/dashboard/trend?days` | daily and monthly series |
| GET | `/dashboard/services?days` | cost by service |
| GET | `/dashboard/forecast?horizon` | monthly forecast with band |
| GET | `/dashboard/waste` | findings by rule and severity |

## Recommendations and approvals

| Method | Path | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/recommendations?account_id&status` | any | list with savings and AI text |
| GET | `/recommendations/{id}` | any | detail |
| GET | `/approvals?account_id` | any | pending queue |
| GET | `/approvals/history` | admin, analyst | decisions and execution results |
| GET | `/approvals/{id}` | any | recommendation + request |
| POST | `/approvals/{id}/approve` | admin | `{"reason": "..."}` |
| POST | `/approvals/{id}/reject` | admin | `{"reason": "..."}` reason required |
| POST | `/approvals/{id}/execute` | admin | `{"dry_run": true, "confirmation": null}` |
| GET | `/audit-logs?limit&offset&action` | admin, analyst | audit trail |

Execution response:

```json
{ "executed": false, "dry_run": true, "mode": "dry_run",
  "result": { "preview": { "action_type": "modify", "monthly_savings": 70.08 } } }
```

Error codes: `400` missing confirmation or reason, `403` wrong role or execution
disabled, `404` unknown resource, `409` not approved / already executed / rule no
longer valid, `502` AWS failure.

## Reports and AI

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/reports/{account_id}/data` | report dataset as JSON |
| GET | `/reports/{account_id}/csv` | CSV download |
| GET | `/reports/{account_id}/pdf` | PDF download |
| POST | `/reports/{account_id}/narrative` | AI executive summary |
| GET | `/ai/status` | provider, model, execution switch |
| POST | `/ai/spend-summary?account_id` | spending narrative |
| POST | `/ai/cost-spike?account_id&window_days` | cost increase explanation |
| GET | `/meta` | version, thresholds, rule catalogue |

AI responses always include `provider`, `model`, `ai_generated` and
`validation_notes`. `ai_generated=false` means the deterministic engine wrote the
text because no key is set or the output failed validation. AI endpoints never
write to AWS.

## Interactive docs

Open `/docs` for the OpenAPI UI with the full request and response schema.
