#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
git pull --ff-only

cd backend
compose="docker compose -f docker-compose.prod.yml"
$compose up -d --build --remove-orphans

for attempt in $(seq 1 60); do
  status=$(docker inspect --format '{{.State.Health.Status}}' "$($compose ps -q ai-paws)")
  if [ "$status" = "healthy" ]; then
    docker image prune -f > /dev/null
    echo "Deployed $(git rev-parse --short HEAD)"
    exit 0
  fi
  sleep 5
done

echo "The API did not become healthy within 5 minutes. Last logs:"
$compose logs --tail 100 ai-paws
exit 1
