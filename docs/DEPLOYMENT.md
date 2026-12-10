# Deployment

## Target and configuration

Use existing GitHub repository `BANOTH-AKHIL-111/AURA-`, release branch `main`, and private GHCR image `ghcr.io/banoth-akhil-111/aura-plus`. Publishing does not require public package visibility. Azure target is Azure for Students, resource group `hcl-fde-rg`, proposed environment `hcl-fde-env` in Malaysia West, app `aura-plus`. Initial sizing is 0.25 vCPU, 0.5 GiB, one maximum replica with scale-to-zero, external HTTPS ingress and target port 8000.

Bootstrap once the environment and permissions are available. Use the tested immutable image digest with a dedicated read-only private GHCR credential for Azure. Put the restricted PostgreSQL DSN and Gemini key in Azure Container Apps Secrets. Map `DATABASE_URL` and `GEMINI_API_KEY` from secret references. Set `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, verified Gemini IDs, active KB version and `APP_ENV=production` as runtime settings. Supabase admin and secret keys are local operator credentials for provisioning only.

Use startup and liveness at `/health` and readiness at `/ready`. Locally built images without a database intentionally return 503 readiness. After setup, configure the GitHub `production` environment with `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` and `AZURE_SUBSCRIPTION_ID`. Verify the exact OIDC subject for the protected repository/environment and assign an app-scoped role with sufficient revision and update permissions. Retain registry credentials and application secrets across image updates.

## Recovery and evidence

The workflow validates the newest authorized `main` commit, updates only the image digest and verifies the ready revision image, frontend, health and database readiness. If verification fails, it attempts to restore the previous image. For manual recovery, redeploy the last verified digest without altering runtime configuration and confirm readiness. Use Azure Console and System Log Stream for startup, image pull and revision status, and the GitHub Actions run for image and authentication failures.

Azure subscription access and the resource group were verified. The environment listing was empty and Azure CLI requests for Microsoft.App registration and environment creation repeatedly failed with Windows connection reset 10054. Active revision and public HTTPS URL are pending. [Azure deployment guidance](https://learn.microsoft.com/en-us/azure/container-apps/github-actions) · [GitHub OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-azure).
