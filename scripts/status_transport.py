"""Bounded HTTPS reads; artifact redirects never forward credentials cross-origin."""

import json
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class SizeLimitError(ValueError):
    """A file exceeds the byte budget for reading it back."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, url):
        return None


def origin(url):
    value = urlsplit(url)
    if (
        value.scheme != "https"
        or not value.hostname
        or value.username
        or value.password
    ):
        raise ValueError("Only authenticated-origin HTTPS reads are supported")
    return value.scheme, value.hostname.lower(), value.port or 443


def read_bytes(url, headers=None, *, limit=5_000_000, artifact=False):
    initial = origin(url)
    headers = dict(headers or {})
    started = monotonic()
    for _ in range(4):
        try:
            with build_opener(NoRedirect()).open(
                Request(url, headers=headers), timeout=15
            ) as response:
                data = bytearray()
                while len(data) <= limit:
                    if monotonic() - started > 30:
                        raise TimeoutError("HTTPS read budget exceeded")
                    chunk = response.read1(min(65_536, limit + 1 - len(data)))
                    if not chunk:
                        break
                    data.extend(chunk)
                if len(data) > limit:
                    raise SizeLimitError("HTTPS response exceeds size limit")
                return bytes(data)
        except HTTPError as error:
            if error.code not in (301, 302, 303, 307, 308) or not error.headers.get(
                "Location"
            ):
                raise
            target = urljoin(url, error.headers["Location"])
            if origin(target) != initial:
                if not artifact:
                    raise ValueError("Cross-origin API redirect refused") from None
                headers = {}
            url = target
    raise ValueError("Too many HTTPS redirects")


def read_json(url, headers=None, *, limit=5_000_000, artifact=False):
    return json.loads(read_bytes(url, headers, limit=limit, artifact=artifact))
