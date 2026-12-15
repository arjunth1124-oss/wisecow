#!/usr/bin/env python3
"""Application health checker.

Requests a URL and reports UP or DOWN from the HTTP status code.
2xx/3xx is UP. 4xx, 5xx, timeouts, refused connections and TLS errors are DOWN.

  python3 app_health.py https://example.com
  python3 app_health.py https://localhost:8443 --cacert certs/tls.crt
  python3 app_health.py https://example.com --count 10 --interval 5

Exit code: 0 = every check was UP, 1 = at least one was DOWN.
"""
import argparse
import http.client
import ssl
import sys
import time
import urllib.error
import urllib.request


def check(url, timeout=5, cacert=None):
    """Return (is_up, detail, seconds)."""
    start = time.monotonic()
    try:
        context = ssl.create_default_context(cafile=cacert)
        with urllib.request.urlopen(url, timeout=timeout, context=context) as r:
            r.read()
            up, detail = True, f"HTTP {r.status}"
    except urllib.error.HTTPError as e:  # the server answered with 4xx or 5xx
        up, detail = False, f"HTTP {e.code}"
    except (OSError, http.client.HTTPException) as e:  # no usable answer
        up, detail = False, f"no response ({getattr(e, 'reason', None) or e!r})"
    return up, detail, time.monotonic() - start


def check_with_retries(url, timeout, cacert, retries):
    """One failed request can be a glitch, so retry before reporting DOWN."""
    for attempt in range(retries + 1):
        if attempt:
            time.sleep(1)
        result = check(url, timeout, cacert)
        if result[0]:
            break
    return result


def main():
    p = argparse.ArgumentParser(description="Check whether an application is up")
    p.add_argument("url")
    p.add_argument("--timeout", type=float, default=5, help="seconds per request")
    p.add_argument("--count", type=int, default=1, help="number of checks")
    p.add_argument("--interval", type=float, default=5, help="seconds between checks")
    p.add_argument("--retries", type=int, default=0, help="retries before DOWN")
    p.add_argument("--cacert", help="CA file for a self-signed certificate")
    args = p.parse_args()
    if not args.url.startswith(("http://", "https://")):
        p.error("url must start with http:// or https://")
    if args.count < 1:
        p.error("--count must be at least 1")
    if args.retries < 0:
        p.error("--retries cannot be negative")

    up_count = 0
    for i in range(args.count):
        if i:
            time.sleep(args.interval)
        up, detail, seconds = check_with_retries(args.url, args.timeout, args.cacert, args.retries)
        up_count += up
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        print(f"{stamp} {'UP  ' if up else 'DOWN'} {args.url} {detail} {seconds * 1000:.0f} ms")
    if args.count > 1:
        print(f"Uptime: {up_count}/{args.count} checks ({100 * up_count / args.count:.1f}%)")
    return 0 if up_count == args.count else 1


if __name__ == "__main__":
    sys.exit(main())
