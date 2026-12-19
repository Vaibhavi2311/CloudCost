# Security model

## Assets

| Asset | Where | Protection |
| --- | --- | --- |
| User passwords | `users.password_hash` | bcrypt, cost 12 |
| JWT signing key | `SECRET_KEY` | environment or Secrets Manager |
| AWS access keys | `aws_accounts.access_key_encrypted` | Fernet, key derived from `SECRET_KEY` |
| AWS role ARN + external id | `aws_accounts` | stored, never returned in full |
| Resource metadata | `resources` | API requires JWT |
| Audit trail | `audit_logs` | append-only from the app |

AWS credentials are never logged, never returned by the API, and never sent to
the LLM. The AI prompt contains resource ids, types, regions, tags and prices
only.

## Access control

| Endpoint group | viewer | analyst | admin |
| --- | --- | --- | --- |
| Read dashboard, resources, recommendations, approvals, reports | yes | yes | yes |
| Run a scan | no | yes | yes |
| Read audit log | no | yes | yes |
| Approve / reject / execute | no | no | yes |
| Add / delete accounts, manage users | no | no | yes |

Role checks are enforced in FastAPI dependencies (`app/api/deps.py`) and again in
the services that make decisions (`workflow.decide`, `executor.execute_action`).
The UI hides buttons, but the backend is the authority.

## Execution guards

`executor.execute_action` checks, in order:

1. Actor role is `admin`.
2. Recommendation status is `approved`.
3. An action request exists with `decision=approved` and `status=approved`.
4. The finding is still `open` and the resource still exists.
5. The rule still matches the resource right now. If not, the action is cancelled
   and both the recommendation and the request are updated.
6. Monthly savings are under `MAX_SINGLE_ACTION_SAVINGS`.
7. Live execution is not requested while `ALLOW_REAL_EXECUTION=false`.
8. The account is not read-only for live changes.
9. Delete actions receive the exact confirmation text `DELETE` when not a dry run.
10. Demo accounts are simulated, never sent to AWS.

Every outcome – success, dry run, failure, cancellation – is written to the audit
log with actor, role and IP.

## Read-only scanning

`Boto3Provider` only calls `Describe*`, `GetMetricStatistics` and
`GetCostAndUsage`. `iam-readonly.json` lists exactly those actions. The scanner
does not call `Terminate*`, `Stop*`, `Modify*` or `Delete*`.

Live execution exists in the same codebase but is off by default. Review
`_real_change` before you enable it, and test with a sandbox AWS account.

## Data handling

* Request bodies are validated by Pydantic, including cross-field rules for
  account connections.
* SQL access uses SQLAlchemy bound parameters.
* CORS allows only `CORS_ORIGINS`.
* The nginx image adds `X-Content-Type-Options`, `X-Frame-Options` and
  `Referrer-Policy` headers.
* Reports are generated in memory; nothing is written to disk.

## Threats and mitigations

| Threat | Mitigation |
| --- | --- |
| Stolen JWT | short-ish expiry (12 h default), `SECRET_KEY` rotation, HTTPS at the edge |
| Stolen database dump | AWS keys are Fernet encrypted; passwords are bcrypt hashes |
| Prompt injection in tags | prompts are data-only; AI output is validated and cannot pick an action |
| AI invents a resource | validator rejects ids that do not match the resource under review |
| AI inflates savings | savings come from the price table; validator rejects savings above resource cost |
| Accidental deletion | admin-only, approval required, dry run first, `DELETE` confirmation, snapshot first |
| Replay of execution | second call returns 409; stored result is reused |
| Malicious insider | every scan, decision and execution is audited with the actor and IP |

## Known limits

* No MFA or SSO. Add an OIDC provider for real deployments.
* Access keys are supported for convenience; IAM roles are the recommended path.
* Tokens are not revocable before expiry. Add a token version column or a
  denylist if you need instant revocation.
* Rate limiting is expected at the load balancer or API gateway.
