# Deployment

## Target and configuration

Use existing GitHub repository `BANOTH-AKHIL-111/AURA-`, release branch `main`, and owner-approved public GHCR image `ghcr.io/banoth-akhil-111/aura-plus`. Azure target is Azure for Students, resource group `hcl-fde-rg`, proposed environment `hcl-fde-env` in Malaysia West, app `aura-plus`. Initial sizing is 0.25 vCPU, 0.5 GiB, one maximum replica with scale-to-zero, external HTTPS ingress and target port 8000.

Bootstrap once the environment and permissions are available. Use the tested immutable image digest. The approved public GHCR package is available to Azure without a pull credential. Put the restricted PostgreSQL DSN and Gemini key in Azure Container Apps Secrets. Map `DATABASE_URL` and `GEMINI_API_KEY` from secret references. Set `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, verified Gemini IDs, active KB version and `APP_ENV=production` as runtime settings. Supabase admin and secret keys are local operator credentials for provisioning only.

Use startup and liveness at `/health` and readiness at `/ready`. Locally built images without a database intentionally return 503 readiness. After setup, configure the GitHub `production` environment with `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` and `AZURE_SUBSCRIPTION_ID`. Verify the exact OIDC subject for the protected repository/environment and assign an app-scoped role with sufficient revision and update permissions. Retain registry credentials and application secrets across image updates.

## Recovery and evidence

The workflow validates the newest authorized `main` commit, updates only the image digest and verifies the ready revision image, frontend, health and database readiness. If verification fails, it attempts to restore the previous image. For manual recovery, redeploy the last verified digest without altering runtime configuration and confirm readiness. Use Azure Console and System Log Stream for startup, image pull and revision status, and the GitHub Actions run for image and authentication failures.

Azure for Students access, the resource group and Microsoft.App registration were verified. The dedicated Entra application, service principal and GitHub production federation credential are configured. GitHub `production` allows only `main` and has the three verified OIDC variables. Both the Container Apps extension and the incremental ARM template path returned Windows connection reset 10054 while attempting to create the environment. App-scoped RBAC, the app revision, runtime secrets and the public HTTPS URL remain pending. [Azure deployment guidance](https://learn.microsoft.com/en-us/azure/container-apps/github-actions) · [GitHub OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-azure).

## Portal or Cloud Shell recovery

The registered Microsoft.App provider lists Malaysia West for managed environments. The resource-group Activity Log shows that earlier Container App and managed environment deletions succeeded. The laptop's Container Apps extension, group template deployment, and direct ARM resource request all returned connection reset 10054. Use an Azure-hosted client to avoid the laptop connection path.

1. Open **Cloud Shell** from the Azure Portal toolbar, select **Bash**, and confirm the active account and subscription. Run the following commands to reuse the approved resource group and create the environment only if it is absent.

   ```bash
   az account set --subscription 'Azure for Students'
   az account show --query '{name:name,state:state}' -o table
   az provider show --namespace Microsoft.App --query registrationState -o tsv
   az containerapp env list --resource-group hcl-fde-rg --query '[].{name:name,location:location}' -o table
   az containerapp env create --resource-group hcl-fde-rg --name hcl-fde-env \
     --location malaysiawest --logs-destination none
   az containerapp env show --resource-group hcl-fde-rg --name hcl-fde-env \
     --query '{name:name,location:location,state:properties.provisioningState}' -o table
   ```

   In the Portal, the equivalent is **Create a resource → Container Apps → Create**, with **Azure for Students**, **hcl-fde-rg**, and **Malaysia West**. Under **Container Apps environment**, select **Create new**, name it **hcl-fde-env**, and choose a Consumption workload profile. Use the existing environment once its state is **Succeeded**.

2. Create the app named **aura-plus** in that environment. Under **Container**, use image source **Docker Hub or other registries** and image `ghcr.io/banoth-akhil-111/aura-plus@sha256:b42df1c27b65e8befd0ddc58730777702114abfd78fac43b86dfc7671a7b091c`. It is an approved public image. Set **Consumption**, **0.25 vCPU**, **0.5 GiB**, and replicas **0–1**. Enable **Ingress → Accepting traffic from anywhere**, use HTTP transport, target port **8000**, and leave **Allow insecure connections** disabled.

3. In the created app, open **Settings → Secrets** and add `database-url` with the verified restricted runtime DSN and `gemini-api-key` with the existing Gemini key. Under **Containers → Edit and deploy**, set `DATABASE_URL` and `GEMINI_API_KEY` to the respective **secret references**. Configure the non-secret variables described above, including `APP_ENV=production`, `KB_VERSION=aura-v1`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `EMBEDDING_MODEL=gemini-embedding-001`, and `EMBEDDING_DIMENSIONS=768`. In **Health probes**, use HTTP on port **8000**, `/health` for startup and liveness, and `/ready` for readiness. Deploy the new revision.

4. Bind the existing service principal to the app resource after it exists. A custom image deployment role can contain `Microsoft.App/containerApps/read`, `Microsoft.App/containerApps/write`, and `Microsoft.App/containerApps/revisions/read`. Define it with an assignable scope in `hcl-fde-rg`, then assign it to the existing `aura-plus-github-deploy` service principal at **aura-plus → Access control (IAM)**. Keep the assignment scoped to the app. The workflow already uses the main-only `production` environment and the verified subject.

5. Check **Overview → Application URL**, then verify `/health` and `/ready`, the active revision image digest, and **Monitoring → Log stream**. Once the first release is healthy, verify a subsequent successful `main` push produces a healthy new revision at the same URL.

[Azure Portal quickstart](https://learn.microsoft.com/en-us/azure/container-apps/quickstart-portal) · [Container Apps health probes](https://learn.microsoft.com/en-us/azure/container-apps/health-probes).

The approved resource group still has no Container App to update. Once the app exists, apply the model change to the existing app with `az containerapp update -g hcl-fde-rg -n aura-plus --set-env-vars GEMINI_MODEL=gemini-3.5-flash-lite`, or set the same environment variable in the Portal when creating its first revision.
