# Security and privacy

## Access and trust boundaries

Proposed MVP uses invited Supabase Auth accounts with verified tokens and server-managed role/group claims. FastAPI validates signature, issuer, audience and expiry with trusted configuration, and enforces requester ownership and analyst assignment-group scope. Requesters can submit and view their own tickets and request analysis. Analysts can read authorized historical evidence, manage scoped tickets and review analytics. Keep protected operations disabled until roles are bootstrapped. A controlled demo alternative needs approval and must preserve identity and role checks for privileged actions. Never trust editable user metadata as authorization.

The React bundle uses same-origin REST calls and holds no private database or Gemini credentials. If browser sign-in uses the Supabase publishable key, treat it as public configuration with no direct access to AURA+ tables. Validate state-changing actions and CSRF protection if a cookie-backed session is chosen, enforce HTTPS, and restrict cross-origin access. Keep short-lived tokens and protect against tokens or raw secrets entering telemetry. Use [private database grants and RLS](08_DATABASE_DESIGN.md), server-side scope enforcement and a separate migration identity. Restrict Swagger in the public demo if needed and keep readiness responses generic.

## Intake, external AI and analyst actions

- Validate and bound payloads, typed filters, logs, page sizes and model schemas. Parameterize database queries and render text safely in the browser.
- Preserve original intake in restricted storage. Build a redacted allowlisted projection for model calls and sourced excerpts. Remove account identifiers, tokens, credentials, personal names, unnecessary contact details and sensitive network identifiers where they appear. Maintain a source pointer for redacted evidence. Apply policy to retention and access for originals, audit and evaluation records.
- Treat intake, logs and historical content as untrusted data. Separate prompt instructions from evidence fields, truncate content, use explicit schemas, validate output and citations independently, and constrain allowable recommendations. Test injection and over/under-redaction. Route high-risk, unsupported or conflicting paths to a human.
- Suggest non-destructive diagnostic observations where appropriate. Privileged changes and actual remediation require analyst authorization in the relevant external system. AURA+ stores advice and decisions without command execution or automated closure.
- Bound time, attempts, per-actor frequency and inference concurrency. Use generic client errors with request IDs and preserve safe partial progress. Test access denials and degraded processing.

## Secrets, observability and audit

Keep local credentials in ignored `.env` files and production credentials in Azure Container Apps Secrets referenced by the runtime. Keep secrets out of GitHub source, Dockerfile, images, GHCR packages, `VITE_` variables, logs and documents. Give the CI deployment identity and registry pull credential separate scopes. No runtime credentials enter ordinary PR checks or image builds.

Record structured request IDs, ticket IDs, safe status/failure codes, timings, actor identities in audit records and lifecycle transitions. Omit raw prompts, original logs, access tokens and connection strings. Restrict log and audit access. Apply a retention period approved for demo data before any real data use. See [monitoring](14_DEPLOYMENT_DESIGN.md) and [Supabase data security](https://supabase.com/docs/guides/database/secure-data).
