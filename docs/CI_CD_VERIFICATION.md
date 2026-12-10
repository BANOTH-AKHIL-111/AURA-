# CI/CD verification

The workflow at [.github/workflows/ci-cd.yml](../.github/workflows/ci-cd.yml) uses a disposable pgvector service, deterministic provider doubles, frontend compilation, container health smoke, a tested image artifact and a GHCR publication job for main. The production job rejects stale branch tips and verifies the Azure image digest in the latest ready revision with HTTPS liveness and readiness. Fork pull requests receive validation only. Release and rollback do not alter application secret references.

The hosted release requires the existing app, private image pull access, repository-scoped OIDC, app-scoped deployment permissions and the production environment variables in [deployment](DEPLOYMENT.md). An automatic follow-up deployment and visible new revision are pending first successful release. Record the run URL, commit digest, revision, stable URL and visible change after both deploy and follow-up verification.

The first authorized push triggered workflow run 48508144411. GitHub's runner split the single-quoted pgvector health command and Docker rejected the stray `-U` flag before tests ran. The workflow now uses `--health-cmd=pg_isready` with a service-level `PGUSER` setting. [First run](https://github.com/BANOTH-AKHIL-111/AURA-/actions/runs/48508144411).

Run 48508369800 passed 27 tests, Vite compilation and container smoke verification. GHCR authenticated and accepted layers, then denied the manifest push. The next workflow publishes one explicit Linux amd64 manifest without build attestations to isolate that failure. Package visibility has not been changed. [Second run](https://github.com/BANOTH-AKHIL-111/AURA-/actions/runs/48508369800).

Run 48508957047 passed verification and published tag `ddaecf54ae6c1f94743ccbf55c177bd964ff47cb`, digest `sha256:2a1c83c1bd44283be7301341791d201242d7ec13a4a580eb6d9ed7a20f8f62e5`. The anonymous registry response returned HTTP 200 with the matching digest. This image contains application source with credentials and datasets excluded. Publication was paused after that finding. The owner approved public AURA+ image releases and publication was re-enabled. Azure deploy stopped before login because `AZURE_CLIENT_ID` was absent. [Third run](https://github.com/BANOTH-AKHIL-111/AURA-/actions/runs/48508957047).

Run 48510018186 passed verification with the SDK transport fix, and publication and deployment were skipped during the visibility pause. [Fourth run](https://github.com/BANOTH-AKHIL-111/AURA-/actions/runs/48510018186).
