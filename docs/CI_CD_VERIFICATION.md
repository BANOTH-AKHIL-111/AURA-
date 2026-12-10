# CI/CD verification

The workflow at [.github/workflows/ci-cd.yml](../.github/workflows/ci-cd.yml) uses a disposable pgvector service, deterministic provider doubles, frontend compilation, container health smoke, a tested image artifact and a GHCR publication job for main. The production job rejects stale branch tips and verifies the Azure image digest in the latest ready revision with HTTPS liveness and readiness. Fork pull requests receive validation only. Release and rollback do not alter application secret references.

The hosted release requires the existing app, private image pull access, repository-scoped OIDC, app-scoped deployment permissions and the production environment variables in [deployment](DEPLOYMENT.md). An automatic follow-up deployment and visible new revision are pending first successful release. Record the run URL, commit digest, revision, stable URL and visible change after both deploy and follow-up verification.

The first authorized push triggered workflow run 48508144411. GitHub's runner split the single-quoted pgvector health command and Docker rejected the stray `-U` flag before tests ran. The workflow now uses `--health-cmd=pg_isready` with a service-level `PGUSER` setting. [First run](https://github.com/BANOTH-AKHIL-111/AURA-/actions/runs/48508144411).

Run 48508369800 passed 27 tests, Vite compilation and container smoke verification. GHCR authenticated and accepted layers, then denied the manifest push. The next workflow publishes one explicit Linux amd64 manifest without build attestations to isolate that failure. Package visibility has not been changed. [Second run](https://github.com/BANOTH-AKHIL-111/AURA-/actions/runs/48508369800).
