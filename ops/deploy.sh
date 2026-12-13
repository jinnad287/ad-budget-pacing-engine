#!/usr/bin/env bash
# Publish the image tested by CI and gate Cloud Run startup on database readiness.
set -euo pipefail

missing=()
for key in PROJECT REGION INSTANCE SERVICE_ACCOUNT REPOSITORY GITHUB_SHA; do
  if [[ -z "${!key:-}" ]]; then missing+=("$key"); fi
done
if (( ${#missing[@]} )); then
  echo "Missing deployment settings: ${missing[*]}" >&2
  exit 2
fi

registry="${REGION}-docker.pkg.dev"
image="$registry/$PROJECT/$REPOSITORY/adpulse:$GITHUB_SHA"
gcloud auth configure-docker "$registry" --quiet
docker tag adpulse:test "$image"
docker push "$image"
digest=$(docker image inspect --format '{{index .RepoDigests 0}}' "$image")
[[ "$digest" == "$registry/$PROJECT/$REPOSITORY/adpulse@sha256:"* ]] || exit 1

bindings="DATABASE_URL=adpulse-db:latest,JWT_SECRET=adpulse-jwt:latest"
bindings+=",ADMIN_EMAIL=adpulse-admin-email:latest,ADMIN_PASSWORD=adpulse-admin-password:latest"
if [[ "${GOOGLE_INTEGRATIONS:-}" == "enabled" ]]; then
  for key in GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET GOOGLE_REFRESH_TOKEN GOOGLE_ACCOUNT_ID GOOGLE_OPERATOR_KEY GOOGLE_ADS_DEVELOPER_TOKEN GOOGLE_ADS_CUSTOMER_ID GOOGLE_SHEET_ID; do
    bindings+=",$key=$key:latest"
  done
  if [[ "${USE_MANAGER:-}" == "enabled" ]]; then
    bindings+=",GOOGLE_MANAGER_ID=GOOGLE_MANAGER_ID:latest"
  fi
fi

gcloud run deploy adpulse --image "$digest" --project "$PROJECT" --region "$REGION" \
  --no-allow-unauthenticated --service-account "$SERVICE_ACCOUNT" \
  --set-cloudsql-instances "$INSTANCE" --min-instances 1 --max-instances 1 \
  --no-cpu-throttling --set-env-vars DEMO_MODE=0 --set-secrets "$bindings" \
  --startup-probe 'httpGet.path=/api/ready,httpGet.port=8080,initialDelaySeconds=2,periodSeconds=5,timeoutSeconds=3,failureThreshold=20' \
  --quiet

gcloud run services describe adpulse --project "$PROJECT" --region "$REGION" \
  --format='table(status.latestReadyRevisionName,status.url)'
