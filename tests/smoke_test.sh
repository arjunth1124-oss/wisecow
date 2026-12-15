#!/usr/bin/env bash
# Checks a running deployment. Usage: tests/smoke_test.sh https://localhost:8443 certs/tls.crt
set -euo pipefail
url=$1
ca=$2

echo "1. HTTPS with certificate verification returns the cow page"
for _ in 1 2 3 4 5; do
  # wisecow serves one request at a time and can drop overlapping ones (see README)
  curl -s --fail --max-time 10 --retry 5 --retry-delay 1 --retry-all-errors --cacert "$ca" "$url" | grep -qF '(oo)'
done

echo "2. Plain HTTP on the TLS port is rejected"
if curl -s --max-time 5 "${url/https/http}" | grep -qF '(oo)'; then
  echo "FAIL: plain HTTP was answered"; exit 1
fi

echo "3. TLS 1.1 is rejected"
if curl -s --max-time 5 --tls-max 1.1 --cacert "$ca" "$url" >/dev/null; then
  echo "FAIL: TLS 1.1 was accepted"; exit 1
fi
echo "All smoke tests passed"
