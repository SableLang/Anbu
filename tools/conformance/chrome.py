"""What the scripts beside this one ask Chrome with: where it is found, the
server its pages come from, and how it is run.

Each script finds it by `sys.path.append`, as Python's `-I` leaves the
script's own folder out.
"""

import glob
import html
import http.server
import os
import re
import shutil
import subprocess
import sys
import threading

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def playwright():
    """The headless shells Playwright installed, the newest first."""
    found = []
    for cache in ("~/Library/Caches", "~/.cache"):
        found += glob.glob(os.path.expanduser(cache + "/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"))
    return sorted(found, key=lambda path: [int(number) for number in re.findall(r"_shell-(\d+)", path)], reverse=True)


CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
] + playwright()


def add_argument(parser):
    parser.add_argument("--chrome", help="the Chrome or Chromium executable (default: CHROME, or where that is not set the usual install paths, or a headless shell of Playwright's); one that is named and cannot be run ends the script")


def executable(candidate):
    """The program a path or a name is; none where there is none to run."""
    if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
        return candidate
    return shutil.which(candidate)


def find_chrome(given):
    """The Chrome to ask; the script ends where there is none. One that is
    named, by --chrome or else by CHROME, is the only one tried: another would
    measure something else without a word."""
    for named, where in ((given, "--chrome"), (os.environ.get("CHROME"), "CHROME")):
        if named:
            return executable(named) or sys.exit("%s names no program that can be run: %s" % (where, named))
    for candidate in CANDIDATES:
        found = executable(candidate)
        if found:
            return found
    sys.exit("no Chrome found: pass --chrome PATH or set CHROME")


def run_chrome(command):
    """What Chrome printed; where it fails, the script ends with its words."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        sys.exit("%s did not end in 120 seconds" % command[0])
    if done.returncode != 0:
        sys.exit("%s ended with %d:\n%s" % (command[0], done.returncode, (done.stderr or done.stdout).strip()))
    return done.stdout


def version(chrome):
    """Its name and version, "Google Chrome for Testing 161.0.8219.4", as
    what it measured or drew says."""
    said = run_chrome([chrome, "--version"]).strip()
    if not re.search(r"\d+\.\d+", said):
        sys.exit("%s --version said no version: %s" % (chrome, said[:200]))
    return " ".join(said.split())


class Server:
    """The repository's root on a loopback port, for as long as the `with`.

    Chrome ends with 0 for a page that is not there, and for text set in
    another font because its own was not found. So what was asked for and
    not found is kept, and `check` ends the script with it: call it before
    anything is written.
    """

    def __init__(self, root=ROOT):
        missed = self.missed = []

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=root, **kwargs)

            def log_message(self, *args):
                pass

            def send_error(self, code, message=None, explain=None):
                # A browser asks for the icon by itself.
                path = getattr(self, "path", "a request")
                if path != "/favicon.ico":
                    missed.append("%s (%d)" % (path, code))
                super().send_error(code, message, explain)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()

    def url(self, page):
        """The address of a file, named from the repository's root."""
        return "http://127.0.0.1:%d/%s" % (self.server.server_address[1], page)

    def check(self):
        if self.missed:
            sys.exit("not found, so nothing is written: " + ", ".join(sorted(set(self.missed))))


def draw(chrome, arguments, scale=1):
    """Runs Chrome as every picture is taken: `scale` device pixels to a CSS
    pixel, in sRGB, on white, with no scroll bars."""
    return run_chrome(
        [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         "--hide-scrollbars", "--force-device-scale-factor=%d" % scale, "--force-color-profile=srgb",
         "--default-background-color=ffffffff", "--virtual-time-budget=10000"] + arguments
    )


def shoot(chrome, url, path, width, height, scale=1):
    draw(chrome, ["--window-size=%d,%d" % (width, height), "--screenshot=" + path, url], scale)
    if not os.path.isfile(path):
        sys.exit("%s took no picture of %s" % (chrome, url))


def printed(dom, start=""):
    """What the page wrote into its `<pre id="out">`, which begins with
    `start` once it has measured."""
    match = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    text = html.unescape(match.group(1)) if match else ""
    if not text or not text.startswith(start):
        sys.exit("the page printed no measurements: " + (text or dom)[:200])
    return text
