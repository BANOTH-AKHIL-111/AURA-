# Known limitations

- The hosted schema is active. Direct runtime login, invited accounts and full KB ingestion depend on the dedicated connection and Auth configuration in the ignored environment. Incomplete import profiles are excluded from retrieval.
- Azure environment provisioning failed with connection resets after Microsoft.App registration was confirmed. The Entra identity, production federation and main-only GitHub deployment settings exist. The app-scoped role, Azure HTTPS, live readiness, console logs and the automatic follow-up deployment remain unverified.
- Independent held-out label review, recommendation scoring, relevant historical judgment, quota measurement and controlled MTTR comparisons are pending. Synthetic data and selected smoke scenarios do not establish real incident accuracy.
- Redaction is bounded and pattern-based, English-only taxonomy is initial, and source priority and resolved timestamps are often unavailable in the standardized original data.
- The analyzer uses a conservative evidence gate and an allowlist of diagnostic observations. Supported recommendations remain subject to mandatory analyst review. Prompt output controls reduce risk while technical correctness still requires human judgment.
- Inference limiting is process-local and supports the initial one-replica deployment. A multi-replica design would require shared rate limiting before expanding access.
- Exact vector search is intentional. The Vite bundle built with a size warning. Supabase and Gemini model availability and quotas can change.
