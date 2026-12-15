# Wisecow on Kubernetes

Containerised deployment of [nyrahul/wisecow](https://github.com/nyrahul/wisecow)
with a CI/CD pipeline and TLS, plus two monitoring scripts.
`wisecow.sh` is unchanged from the original project (Apache 2.0).

```
client --HTTPS--> Service :443 --> tls-proxy (socat) :8443 --HTTP, inside the pod--> wisecow :4499
```

| Path | Purpose |
|---|---|
| `Dockerfile` | Image for the app and the TLS proxy, runs as a non-root user |
| `kind-config.yaml` | Local cluster that exposes the Service on `localhost:8443` |
| `k8s/` | Deployment (2 replicas) and NodePort Service |
| `.github/workflows/ci-cd.yaml` | Test, build and push to GHCR, deploy to kind, test over HTTPS |
| `scripts/create-tls-secret.sh` | Creates a self-signed certificate and the Kubernetes Secret |
| `scripts/system_health.py` | Problem 2, objective 1 |
| `scripts/app_health.py` | Problem 2, objective 4 |
| `tests/` | Unit tests and deployment smoke test |

## Run it locally

Needs Docker, [kind](https://kind.sigs.k8s.io/), kubectl, openssl and Python 3.

```bash
docker build -t wisecow:local .
kind create cluster --config kind-config.yaml --wait 120s
kind load docker-image wisecow:local

bash scripts/create-tls-secret.sh
kubectl apply -f k8s/
kubectl rollout status deployment/wisecow

curl --cacert certs/tls.crt https://localhost:8443
bash tests/smoke_test.sh https://localhost:8443 certs/tls.crt
```

A browser shows a warning because the certificate is self-signed. Clean up with `kind delete cluster`.

## CI/CD

Every push to `main` runs:

1. **test**: shellcheck and unit tests
2. **build-and-push**: pushes the image to GitHub Container Registry, tagged with the commit SHA
3. **deploy**: pulls that image, deploys it to a temporary kind cluster and tests it over HTTPS

The kind cluster exists only during the run. To deploy to a permanent cluster, replace the
"Create the cluster" step with that cluster's credentials.

## Monitoring scripts

They use only the Python standard library. `system_health.py` needs Linux.

```bash
python3 scripts/system_health.py --cpu 80 --memory 80 --disk 80
python3 scripts/app_health.py https://localhost:8443 --cacert certs/tls.crt --count 5 --interval 2 --retries 3
python3 -m unittest discover -s tests -v
```

## Known limitations

- **Overlapping requests can be dropped.** `wisecow.sh` starts a new `nc` for each request, so it
  serves one at a time. With 10 parallel requests to one instance, 4 succeeded; with client retries
  all 10 did. The smoke test and health check therefore retry. A real fix is to replace the `nc`
  loop with a concurrent server.
- The app returns 200 for every path and sends no `Content-Type` header.
- Fortune text is not HTML-escaped, and `cowsay $mod` is unquoted, so `*` expands to file names.
- The certificate is self-signed. Production should use a trusted CA, for example through cert-manager.
