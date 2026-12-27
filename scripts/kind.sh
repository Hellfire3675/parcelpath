#!/usr/bin/env bash
# Run from the repository root after building parcelpath:local.
set -euo pipefail
tag="${1:-local}"
image="parcelpath:$tag"
if [[ "$tag" != local ]]; then
  docker tag parcelpath:local "$image"
fi
kind create cluster --name parcelpath --wait 120s \
  --image kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed
kind load docker-image "$image" --name parcelpath
kubectl --context kind-parcelpath kustomize deploy |
  sed "s|image: parcelpath:local|image: $image|" |
  kubectl --context kind-parcelpath apply -f -
kubectl --context kind-parcelpath apply -k monitoring
kubectl --context kind-parcelpath -n parcelpath rollout status deployment --timeout=240s
kubectl --context kind-parcelpath -n parcelpath get pods -o wide
