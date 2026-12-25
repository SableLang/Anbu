"""Downloads a file for the fetch scripts beside this one, trying again where
the server is busy or the connection breaks: one 503 of GitHub's file server
is no failure of a suite.

Each script finds it by `sys.path.append`, as Python's `-I` leaves the
script's own folder out.
"""

import http.client
import sys
import time
import urllib.error
import urllib.request

# How long it waits before each new try, in seconds.
WAITS = (2, 5, 15, 30)

# The answers that may be another a moment later.
BUSY = (429, 500, 502, 503, 504)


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
            if wait is None:
                raise
            reason = str(error) or type(error).__name__
        print(f"{url}: {reason}, tried again in {wait} s", file=sys.stderr)
        sleep(wait)
    raise AssertionError("the last try returns or raises")
