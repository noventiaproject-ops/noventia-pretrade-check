# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""HTTP helpers (standard library only) and the fetch record every number carries."""
import json
import time
import urllib.error
import urllib.request

USER_AGENT = "noventia-pretrade-check/0.1 (+support@noventia.xyz)"


class SourceUnavailable(RuntimeError):
    """A source could not be read. Callers fail closed: the source is reported as not_read."""


def utc_now():
    t = time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int(t % 1 * 1000):03d}Z"


def http_json(url, headers=None, body=None, timeout=25):
    """GET (or POST when body is given). Returns (json, fetchedAt ISO UTC, HTTP Date header)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", USER_AGENT)
    if data:
        req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode()
        fetched = utc_now()
        return json.loads(raw), fetched, r.headers.get("Date")


def get_with_retry(url, headers=None, label="source", tries=3, backoff=(4, 12, 30), body=None):
    """Retry on 429 and 5xx with a short backoff. Anything else, or the last failure, raises SourceUnavailable
    with the public URL and the status only (request headers are never reported)."""
    last = None
    for i in range(tries):
        try:
            return http_json(url, headers=headers, body=body)
        except urllib.error.HTTPError as e:
            last = f"{label}: HTTP {e.code}"
            if (e.code == 429 or e.code >= 500) and i < tries - 1:
                time.sleep(backoff[min(i, len(backoff) - 1)])
                continue
            raise SourceUnavailable(last) from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            last = f"{label}: not reachable ({type(e).__name__})"
            if i < tries - 1:
                time.sleep(2)
                continue
            raise SourceUnavailable(last) from None
    raise SourceUnavailable(last or f"{label}: failed")
