"""Downloads a file for the fetch scripts beside this one, trying again where
the server is busy or the connection breaks: one 503 of GitHub's file server
is no failure of a suite. What is downloaded, or was before and is in a cache, is
compared with what the script pins (`cached`).

Each script finds it by `sys.path.append`, as Python's `-I` leaves the
script's own folder out.
"""

import hashlib
import http.client
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

# A generic client name: never anything about the user or their project.
USER_AGENT = "anbu-conformance-fetch/1 (python-urllib)"

# How long it waits before each new try, in seconds.
WAITS = (2, 5, 15, 30)

# The answers that may be another a moment later.
BUSY = (429, 500, 502, 503, 504)


def is_lasting(error):
    """Whether a failure is the same at each new try: a certificate that is
    refused, or what urllib says in words of its own (an unknown scheme)."""
    reason = getattr(error, "reason", None)
    return isinstance(error, ssl.SSLCertVerificationError) or isinstance(error, urllib.error.URLError) and isinstance(reason, (str, ssl.SSLCertVerificationError))


def read(request, timeout=120, waits=WAITS, open_url=urllib.request.urlopen, sleep=time.sleep):
    """The bytes of a URL or a `urllib.request.Request`. The last failure is
    raised, and so is at once one that no new try mends (404, say)."""
    url = request if isinstance(request, str) else request.full_url
    for wait in (*waits, None):
        try:
            with open_url(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if wait is None or error.code not in BUSY:
                raise
            reason = f"HTTP {error.code}"
        except (OSError, http.client.HTTPException) as error:
            # URLError, a time-out and a reset connection are OSErrors.
            if wait is None or is_lasting(error):
                raise
            reason = str(error) or type(error).__name__
        print(f"{url}: {reason}, tried again in {wait} s", file=sys.stderr)
        sleep(wait)
    raise AssertionError("the last try returns or raises")


def fetch(url, headers=None):
    """The bytes of a URL; the script ends with the URL and the reason where
    it cannot be had."""
    try:
        return read(urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})}))
    except (OSError, http.client.HTTPException) as error:
        sys.exit(f"{url}: {str(error) or type(error).__name__}")


class Refused(Exception):
    """Data that is not what a script pins, and what it is instead."""


def sha256(expected):
    """Takes data of this SHA-256, and gives it back as it is."""

    def accept(data):
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            raise Refused(f"SHA-256 {actual}, expected {expected}")
        return data

    return accept


def git_blob(expected):
    """Takes the file git calls by this name, as a listing of a tree at a
    commit gives it, and gives it back as it is."""

    def accept(data):
        actual = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        if actual != expected:
            raise Refused(f"git's name for it is {actual}, expected {expected}")
        return data

    return accept


def pinned(url, accept, headers=None):
    """What `accept` makes of a download; the script ends where it raises
    `Refused`."""
    data = fetch(url, headers)
    try:
        return accept(data)
    except Refused as why:
        sys.exit(f"{url}: what was downloaded is not what is pinned: {why}")


def cached(url, path, accept, use_cache=True, headers=None):
    """What `accept` makes of the file at `path`, or else of a download, which
    is then put there; and whether it came from the cache. A cached file that
    `accept` refuses is said and downloaded again, so it stops one run at
    most. With `use_cache` false the download replaces it at once."""
    path = str(path)
    if use_cache and os.path.isfile(path):
        with open(path, "rb") as file:
            data = file.read()
        try:
            return accept(data), True
        except Refused as why:
            print(f"{path}: the cached copy is not what is pinned, so it is downloaded again: {why}", file=sys.stderr)
            os.remove(path)
    data = []

    def keep(downloaded):
        data.append(downloaded)
        return accept(downloaded)

    accepted = pinned(url, keep, headers)
    replace(path, data[0])
    return accepted, False


def replace(path, data):
    """Writes a file whole or not at all: beside it, and then in its place."""
    path = str(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".part", "wb") as file:
        file.write(data)
    os.replace(path + ".part", path)
