#!/usr/bin/env bash
# Run one service's pytest suite with coverage INSIDE that service's Docker image (what CI's `test` jobs do).
#   scripts/test-in-docker.sh <service> <python-package> [min-coverage] [out-dir]
#   scripts/test-in-docker.sh api-service api_service 50
# Writes <out-dir>/coverage.xml and <out-dir>/summary.md (markdown table). Exits non-zero if tests fail or
# coverage is under min-coverage. Offline apart from installing pytest-cov: no API keys, no GCS.
set -euo pipefail
service=$1 package=$2 min=${3:-0} out=${4:-coverage-out/$1}
cd "$(dirname "$0")/.."

image="ci-test-$service"
if [ "$service" = ml-workflow ]; then
  # not a compose service: a plain image build
  docker build -t "$image" "src/$service"
else
  # compose supplies the extra build contexts (compiler, generator); --profile jobs includes generator etc.
  docker compose --profile jobs build "$service"
  # config --images also lists dependencies (chromadb); keep the one built for this service
  docker tag "$(docker compose --profile jobs config --images "$service" | grep -- "-$service\$")" "$image"
fi

mkdir -p "$out" && chmod a+rwx "$out"   # api-service runs as uid 10001
extra=()
# generator's brickspec tests load trainer.best_of_n from model-training's source at /model-training
# (generator/student.py import_trainer), which loads model_evaluation.geometry from the folder next to it.
# Both stay out of the image so torch does too.
if [ "$service" = generator ]; then
  extra=(-v "$PWD/src/model-training:/model-training:ro" -v "$PWD/src/model-evaluation:/model-evaluation:ro")
fi
docker run --rm --entrypoint bash \
  -v "$PWD/.coveragerc:/ci/.coveragerc:ro" -v "$PWD/$out:/out" ${extra[@]+"${extra[@]}"} \
  "$image" -c "
    uv pip install --quiet --python \"\$(command -v python)\" pytest-cov &&
    pytest -q -p no:cacheprovider --cov=$package --cov-config=/ci/.coveragerc \
      --cov-report=term --cov-report=xml:/out/coverage.xml --cov-fail-under=$min
    rc=\$?
    coverage report --format=markdown > /out/summary.md || true
    exit \$rc"
