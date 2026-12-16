#!/usr/bin/env bash
# Runs on the droplet, from the "Deploy (Docker)" workflow: write the
# compose variables, migrate and (re)start the backend of one stage.
#
#   bash deploy.sh <stage> <deploy dir> <image> <tag> <port> <aws profile> <mem limit>
#
# The workflow copies this file next to compose.yml and runs it as a file,
# not piped through stdin: `docker compose run` reads stdin, and would
# otherwise swallow the rest of the script.
set -euo pipefail

STAGE=$1 DEPLOY_DIR=$2 IMAGE=$3 IMAGE_TAG=$4
BACKEND_PORT=$5 AWS_PROFILE=$6 MEM_LIMIT=$7

cd "$DEPLOY_DIR"

if [ ! -f app.env ]; then
    echo "app.env is missing in $DEPLOY_DIR (see docs/DOCKER_DEPLOY.md)" >&2
    exit 1
fi
# .env is written by this script; refuse to overwrite one that holds
# application settings (e.g. the pm2 deploy dir).
if [ -f .env ] && grep -q '^DB__URL' .env; then
    echo "$DEPLOY_DIR/.env holds app settings: refusing to overwrite it" >&2
    exit 1
fi

cat > .env <<ENV
COMPOSE_PROJECT_NAME=hermadata-$STAGE
IMAGE=$IMAGE
IMAGE_TAG=$IMAGE_TAG
BACKEND_PORT=$BACKEND_PORT
AWS_PROFILE=$AWS_PROFILE
MEM_LIMIT=$MEM_LIMIT
ENV

echo "--- pull $IMAGE:$IMAGE_TAG"
docker compose pull --quiet
echo "--- migrate"
docker compose run --rm -T --no-deps backend alembic upgrade head
echo "--- start"
docker compose up -d --wait --wait-timeout 120
docker compose ps
# Drop hermadata images no container uses any more; a rollback pulls the
# old tag back from GHCR.
docker image prune -af \
    --filter "label=org.opencontainers.image.title=hermadata-backend"
echo "--- deployed $STAGE at $IMAGE_TAG"
