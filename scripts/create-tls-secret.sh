#!/usr/bin/env bash
# Creates a self-signed certificate and stores it in the "wisecow-tls" Secret.
# The key stays in ./certs, which git ignores.
set -euo pipefail

mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
  -keyout certs/tls.key -out certs/tls.crt \
  -subj "/CN=wisecow.local" \
  -addext "subjectAltName=DNS:wisecow.local,DNS:localhost,IP:127.0.0.1"

kubectl create secret tls wisecow-tls \
  --cert=certs/tls.crt --key=certs/tls.key \
  --dry-run=client -o yaml | kubectl apply -f -
