# Project 2 · Delivery to Kubernetes

[GitHub Actions workflow](../.github/workflows/delivery.yml) · [Run history](https://github.com/Hellfire3675/parcelpath/actions/workflows/delivery.yml)

Pull requests, main pushes and manual runs execute the tests and spin up an isolated integration environment on a hosted Ubuntu runner. Main pushes and manual main runs can publish the preview. Only the publishing job has permission to deploy to Pages.

1. **Test** runs pytest, validates Compose and checks both Prometheus configurations and the alert tests with promtool.
2. **Deploy** builds the application once, runs it with Docker Compose and verifies HTTP, metrics and dashboard provisioning. It tags that same local image with the commit SHA and loads it into a disposable kind cluster. Kustomize generates the monitoring ConfigMaps. Kubernetes readiness probes gate the rollouts.
3. **Verify** waits for two distinct API targets, exercises a known tour and a validation error, and queries the optimization count through Grafana. Chrome checks both planners and captures the running dashboard. The workflow tears down the cluster at the end of the job.
4. **Publish** releases the static preview and captured images to Pages after successful checks. On a fork, select GitHub Actions as the Pages source before publishing.

## Reproduce the cluster

Use Docker, Bash, kubectl and kind v0.33.0. Run from the repository root with local ports 8000, 9090 and 3000 free. The script creates a cluster named `parcelpath` and kind sets your current context. To isolate that change in a fresh Bash session, use a separate kubeconfig.

```sh
export KUBECONFIG="$(mktemp -d)/config"
docker build -t parcelpath:local ./app
bash scripts/kind.sh "$(git rev-parse HEAD)"
kubectl -n parcelpath get pods,svc
kubectl -n parcelpath port-forward svc/parcelpath 8000:8000 &
kubectl -n parcelpath port-forward svc/prometheus 9090:9090 &
kubectl -n parcelpath port-forward svc/grafana 3000:3000 &
python scripts/verify.py 2
```

Browse the [planner](http://127.0.0.1:8000) and [dashboard](http://127.0.0.1:3000/d/parcelpath). Port forwarding the app service selects one pod for that session. Prometheus discovers both pods via DNS. To investigate a rollout, run `kubectl -n parcelpath describe pods` and `kubectl -n parcelpath logs -l app=parcelpath --tail=50`. To remove this disposable cluster, run `kind delete cluster --name parcelpath`.

## Longer-lived deployment

The checked-in manifests assume local images and the `cluster.local` DNS suffix. A persistent installation requires an existing cluster and a registry it can read. Publish the tested image to that registry and replace `parcelpath:local` with the immutable image reference in [app.yaml](app.yaml) before applying `kubectl apply -k deploy` and `kubectl apply -k monitoring` to the intended context. Check `kubectl -n parcelpath rollout status deployment/parcelpath`. A previous application revision can be restored with `kubectl -n parcelpath rollout undo deployment/parcelpath` when one exists.

The services are internal. Keep them on a trusted network. Add access controls, TLS, persistent storage and an alert destination before exposing or operating them beyond a lab.
