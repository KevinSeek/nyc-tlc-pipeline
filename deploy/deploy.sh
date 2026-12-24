#!/usr/bin/env bash

# Colours only when printing to a terminal; empty in systemd logs
RED="" GREEN="" YELLOW="" BLUE="" PURPLE="" CYAN_BG="" RESET=""
if [[ -t 1 ]]; then
    RED=$'\033[0;31m'
    GREEN=$'\033[0;32m'
    YELLOW=$'\033[1;33m'
    BLUE=$'\033[1;34m'
    PURPLE=$'\033[1;35m'
    CYAN_BG=$'\033[1;36m'
    RESET=$'\033[0m'
fi

# Pull the pipeline image; deploy and smoke-test it if it hasn't passed smoke yet.

# Stop on: a failed command, an unset variable, a failure inside a pipe
set -euo pipefail

# Run from this script's folder, so compose.yml and .env are found
cd "$(dirname "${BASH_SOURCE[0]}")"

STATE_FILE=".last-smoke-ok"

log() {
    echo "${CYAN_BG}DEPLOY:${RESET} $*"
    return 0
}

# 0. Initiate the run 
TIMESTAMP=$(date "+%Y-%m-%dT%H:%M:%S%z")
log "${PURPLE}Starting Run @ ${TIMESTAMP}...${RESET}"

# 1. Pull Prefect. A failure only warns: its tag is pinned, so a local copy is fine
if ! docker compose pull --quiet prefect-server; then
    log "${YELLOW}WARN prefect-server pull failed, continuing with the local image.${RESET}"
fi

# 2. Pull the pipeline. A failure stops the script (set -e)
docker compose pull --quiet pipeline

# 3. Get the image name from compose, then its ID
image_ref="$(docker compose config --images pipeline | grep nyc-tlc-pipeline)"
new_id="$(docker image inspect --format '{{.Id}}' "$image_ref")"

# 4. Read the last ID that passed; empty on the first run, `|| true` prevent script stop
last_ok_id="$(cat "$STATE_FILE" 2>/dev/null || true)"

# 5. Make sure Prefect is running; does nothing if it's already up to date
docker compose up -d

# 6. If already passed, then no smoke run needed
if [[ "$new_id" == "$last_ok_id" ]]; then
    log "${BLUE}no change, $new_id already passed smoke${RESET}"
    exit 0
fi

# 7. Run smoke and check its exit code; ID saved only after a pass, a failed image is retried.
log "running smoke for $new_id"
if docker compose run --rm pipeline; then
    echo "$new_id" > "$STATE_FILE"
    log "${GREEN}OK smoke passed for ${new_id}${RESET}"
else
    # systemd marks the service as failed, so there is no false green.
    log "${RED}FAIL smoke failed for $new_id, will retry on the next run${RESET}"
    exit 1
fi
