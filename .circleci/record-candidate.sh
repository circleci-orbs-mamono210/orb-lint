#!/usr/bin/env bash
set -euo pipefail

# Orb Tools has already read dist/orb.yml and sent the continuation.
# Use the original workspace member only as an independent reference.
if [[ ! ${CANDIDATE_SHA:?} =~ ^[0-9a-f]{40}$ ||
      $CANDIDATE_SHA != "${CIRCLE_SHA1:?}" ||
      $CANDIDATE_SHA != "$(git rev-parse HEAD)" ]]; then
  echo "Candidate, job and checkout revisions must match" >&2
  exit 1
fi
test -s dist/orb.yml
tar -xOzf "${1:?workspace archive required}" ./orb.yml | cmp - dist/orb.yml

pipeline="https://app.circleci.com/pipelines/gh/${CIRCLE_PROJECT_USERNAME:?}/${CIRCLE_PROJECT_REPONAME:?}/${PIPELINE_NUMBER:?}"
(
  cd dist
  sha256sum orb.yml | tee orb.yml.sha256
  read -r digest _ < orb.yml.sha256
  jq -n --arg revision "$CANDIDATE_SHA" --arg sha256 "$digest" \
    --arg pipeline "$pipeline" --arg job "${CIRCLE_BUILD_URL:?}" \
    '{revision: $revision, file: "orb.yml", sha256: $sha256, pipeline: $pipeline, job: $job}' \
    | tee candidate.json
)
# store_artifacts can run after a failed step. Stage only verified files.
mkdir candidate
mv dist/orb.yml dist/orb.yml.sha256 dist/candidate.json candidate/
