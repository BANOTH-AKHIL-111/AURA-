#!/usr/bin/env bash
set -euo pipefail
set +x

image=${1:-}
if [[ ! $image =~ ^ghcr\.io/banoth-akhil-111/aura-plus@sha256:[[:xdigit:]]{64}$ ]]; then
  printf 'Pass the verified immutable AURA+ GHCR image as the first argument.\n' >&2
  exit 2
fi

group=hcl-fde-rg
region=malaysiawest
environment=hcl-fde-env
app=aura-plus
principal=1777ba3c-0b26-44b6-b26c-c5abd2776405
role='AURA Plus Container App Deployment'

az account set --subscription 'Azure for Students'
group_id=$(az group show -g "$group" --query id -o tsv)
env_id=$(az resource list -g "$group" --resource-type Microsoft.App/managedEnvironments \
  --query "[?name=='$environment'].id | [0]" -o tsv)
if [[ -z $env_id ]]; then
  env_id=$(az containerapp env create -g "$group" -n "$environment" -l "$region" \
    --enable-workload-profiles true --logs-destination none --query id -o tsv)
fi
env_location=$(az containerapp env show -g "$group" -n "$environment" --query location -o tsv)
if [[ $env_location != "$region" ]]; then
  printf 'The existing Container Apps environment is in %s. Expected %s.\n' "$env_location" "$region" >&2
  exit 1
fi

app_id=$(az resource list -g "$group" --resource-type Microsoft.App/containerApps \
  --query "[?name=='$app'].id | [0]" -o tsv)
if [[ -z $app_id ]]; then
  umask 077
  work=$(mktemp -d)
  trap 'rm -f -- "$work/app.yaml" "$work/role.json"; rmdir -- "$work"' EXIT
  read -rsp 'Restricted runtime DATABASE_URL from .env: ' runtime_database_url; printf '\n'
  read -rsp 'GEMINI_API_KEY from .env: ' runtime_gemini_key; printf '\n'
  read -rp 'SUPABASE_URL from .env: ' runtime_supabase_url
  read -rsp 'SUPABASE_PUBLISHABLE_KEY from .env: ' runtime_publishable_key; printf '\n'
  export runtime_database_url runtime_gemini_key runtime_supabase_url runtime_publishable_key
  python3 - "$work/app.yaml" "$env_id" "$image" "$region" <<'PY'
import json
import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

manifest, environment_id, image, region = sys.argv[1:]
database_url = os.environ["runtime_database_url"]
database_user = unquote(urlsplit(database_url).username or "").split(".", 1)[0]
if database_user != "aura_runtime":
    sys.exit("Supply the restricted aura_runtime DSN from DATABASE_URL.")
settings = {
    "SUPABASE_URL": os.environ["runtime_supabase_url"],
    "SUPABASE_PUBLISHABLE_KEY": os.environ["runtime_publishable_key"],
    "GEMINI_MODEL": "gemini-3.5-flash-lite",
    "EMBEDDING_MODEL": "gemini-embedding-001",
    "EMBEDDING_DIMENSIONS": "768",
    "RETRIEVAL_TOP_K": "5",
    "SIMILARITY_THRESHOLD": "0.85",
    "KB_VERSION": "aura-v1",
    "APP_ENV": "production",
    "LOCAL_DASHBOARD": "false",
    "LOG_LEVEL": "INFO",
    "PORT": "8000",
}
secrets = {"database-url": database_url, "gemini-api-key": os.environ["runtime_gemini_key"]}
if not all(settings.values()) or not all(secrets.values()):
    sys.exit("Complete all required settings.")
probes = [
    {"type": kind, "httpGet": {"path": path, "port": 8000},
     "periodSeconds": 5, "timeoutSeconds": 4, "failureThreshold": failures}
    for kind, path, failures in [("Startup", "/health", 30), ("Readiness", "/ready", 6),
                                 ("Liveness", "/health", 6)]
]
payload = {
    "location": region,
    "properties": {
        "managedEnvironmentId": environment_id,
        "workloadProfileName": "Consumption",
        "configuration": {
            "activeRevisionsMode": "Single",
            "ingress": {"external": True, "targetPort": 8000, "transport": "http", "allowInsecure": False},
            "secrets": [{"name": key, "value": value} for key, value in secrets.items()],
        },
        "template": {
            "scale": {"minReplicas": 0, "maxReplicas": 1},
            "containers": [{
                "name": "aura-plus", "image": image, "resources": {"cpu": 0.25, "memory": "0.5Gi"},
                "env": [{"name": name, "value": value} for name, value in settings.items()] + [
                    {"name": "DATABASE_URL", "secretRef": "database-url"},
                    {"name": "GEMINI_API_KEY", "secretRef": "gemini-api-key"},
                ],
                "probes": probes,
            }],
        },
    },
}
Path(manifest).write_text(json.dumps(payload), encoding="utf-8")
PY
  unset runtime_database_url runtime_gemini_key runtime_supabase_url runtime_publishable_key
  app_id=$(az containerapp create -g "$group" -n "$app" --environment "$env_id" \
    --yaml "$work/app.yaml" --only-show-errors --query id -o tsv)
  rm -f -- "$work/app.yaml"
fi

fqdn=$(az containerapp show -g "$group" -n "$app" --query properties.configuration.ingress.fqdn -o tsv)
[[ -n $fqdn ]]
deployed_image=$(az containerapp show -g "$group" -n "$app" --query 'properties.template.containers[0].image' -o tsv)
if [[ $deployed_image != "$image" ]]; then
  printf 'The existing app uses image %s. Review its configuration before updating it.\n' "$deployed_image" >&2
  exit 1
fi
printf 'Public URL: https://%s\n' "$fqdn"
curl -fsS --retry 12 --retry-all-errors --retry-delay 5 --max-time 15 "https://$fqdn/health"
curl -fsS --retry 12 --retry-all-errors --retry-delay 5 --max-time 15 "https://$fqdn/ready"
printf '\n'
az containerapp show -g "$group" -n "$app" --query properties.latestReadyRevisionName -o tsv

if [[ -z ${work:-} ]]; then
  umask 077
  work=$(mktemp -d)
  trap 'rm -f -- "$work/role.json"; rmdir -- "$work"' EXIT
fi
role_id=$(az role definition list --name "$role" --scope "$group_id" --query '[0].name' -o tsv)
if [[ -z $role_id ]]; then
  jq -n --arg role "$role" --arg scope "$group_id" '{Name:$role,IsCustom:true,
    Description:"Update the AURA Plus production app and read its revisions.",
    Actions:["Microsoft.App/containerApps/read","Microsoft.App/containerApps/write","Microsoft.App/containerApps/revisions/read"],
    NotActions:[],AssignableScopes:[$scope]}' > "$work/role.json"
  role_id=$(az role definition create --role-definition "$work/role.json" --query name -o tsv)
fi
assignment=$(az role assignment list --scope "$app_id" \
  --query "[?principalId=='$principal' && roleDefinitionName=='$role' && scope=='$app_id'].id | [0]" -o tsv)
if [[ -z $assignment ]]; then
  az role assignment create --assignee-object-id "$principal" --assignee-principal-type ServicePrincipal \
    --role "$role_id" --scope "$app_id" --query '{role:roleDefinitionName,scope:scope}' -o table
fi
