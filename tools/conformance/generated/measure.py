#!/usr/bin/env python3
"""Measure the generated-content fixtures in Chrome: markers, counters and query containers (#581).

`generated.html` beside this script holds the fixtures — lists of
`display: list-item` elements, their `::marker`s, `list-style-*`,
`counter()`s and `@counter-style` rules, and containers, their units and
their `@container` queries — in the test font TestMono. A
generated box's text and place are not in the DOM a page's script can read,
so this script serves the repository's root on a loopback port, opens the
page in headless Chrome over its DevTools pipe (`--remote-debugging-pipe`),
builds each fixture in turn, and reads the layout tree Chrome made of it
(`DOMSnapshot.captureSnapshot`): every element's border box, and the text
and rectangle of each `::marker`, `::before` and `::after`. It writes them
to `tests/GeneratedChromeCases.tsv` (or `--out`), which
`GeneratedContentConformanceTests` reads and lays out again.

Nothing is downloaded: the page and its fixtures are ours, and Chrome is the
one on the machine (see ../chrome.py for where it is looked for). The
output is small and committed, as no CI runner has the browser to make it.

    python3 -I tools/conformance/generated/measure.py [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import contextlib
import json
import os
import select
import subprocess
import sys
import tempfile
import time

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import chrome as browser  # noqa: E402

SCALE = 2


# How long Chrome may take to answer, in seconds.
LIMIT = 120


class Pipe:
    """The DevTools protocol over the pipe Chrome reads on fd 3 and writes on
    fd 4. Where Chrome ends, or does not answer, the script does, with why."""

    def __init__(self, chrome):
        to_read, self.to_write = os.pipe()
        self.from_read, from_write = os.pipe()

        def descriptors():
            os.dup2(to_read, 3)
            os.dup2(from_write, 4)

        self.said = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            [chrome, "--headless", "--remote-debugging-pipe", "--no-first-run", "--no-default-browser-check",
             "--disable-gpu", "--force-device-scale-factor=%d" % SCALE, "about:blank"],
            close_fds=False, preexec_fn=descriptors, stdout=subprocess.DEVNULL, stderr=self.said,
        )
        os.close(to_read)
        os.close(from_write)
        self.pending = b""
        self.last = 0
        self.there = True

    def call(self, method, params=None, session=None):
        self.last += 1
        message = {"id": self.last, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session
        try:
            os.write(self.to_write, json.dumps(message).encode() + b"\0")
        except BrokenPipeError:
            self.ended()
        until = time.monotonic() + LIMIT
        while True:
            while b"\0" not in self.pending:
                if not select.select([self.from_read], [], [], max(0, until - time.monotonic()))[0]:
                    self.there = False
                    sys.exit("Chrome did not answer %s in %g seconds" % (method, LIMIT))
                chunk = os.read(self.from_read, 1 << 20)
                if not chunk:
                    self.ended()
                self.pending += chunk
            one, self.pending = self.pending.split(b"\0", 1)
            answer = json.loads(one)
            if answer.get("id") == self.last:
                if "error" in answer:
                    sys.exit("%s: %s" % (method, answer["error"]))
                return answer["result"]

    def ended(self):
        self.there = False
        self.stop()
        self.said.seek(0)
        said = self.said.read().decode("utf-8", "replace").strip()
        sys.exit("Chrome closed its pipe, and ended with %d%s" % (self.process.returncode, ":\n" + said if said else ""))

    def stop(self):
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def close(self):
        if self.there:
            try:
                self.call("Browser.close")
            except SystemExit:
                pass
        elif self.process.poll() is None:
            self.process.kill()
        self.stop()
        self.said.close()
        os.close(self.to_write)
        os.close(self.from_read)


def field(text):
    return "-" if text == "" else text.replace("\t", " ").replace("\n", " ")


def rect(bounds):
    return ",".join("%g" % (round(v / SCALE * 64) / 64) for v in bounds)


def union(boxes):
    left = min(b[0] for b in boxes)
    top = min(b[1] for b in boxes)
    right = max(b[0] + b[2] for b in boxes)
    bottom = max(b[1] + b[3] for b in boxes)
    return [left, top, right - left, bottom - top]


def read(snapshot):
    """Each fixture node's border box, and each generated box's text and rectangle."""
    strings = snapshot["strings"]
    document = snapshot["documents"][0]
    nodes = document["nodes"]
    layout = document["layout"]
    pseudo = dict(zip(nodes["pseudoType"]["index"], (strings[v] for v in nodes["pseudoType"]["value"])))
    ids = {}
    for index, attributes in enumerate(nodes["attributes"]):
        for k in range(0, len(attributes), 2):
            if strings[attributes[k]] == "data-id":
                ids[index] = int(strings[attributes[k + 1]])
    elements = {}
    texts = {}
    pieces = {}
    own = {}
    for k, index in enumerate(layout["nodeIndex"]):
        bounds = layout["bounds"][k]
        text = strings[layout["text"][k]] if layout["text"][k] >= 0 else ""
        if index in pseudo:
            # A pseudo-element's box, then its text, are layout objects of
            # its node: the text's boxes are what it draws.
            if text != "":
                texts[index] = texts.get(index, "") + text
                pieces.setdefault(index, []).append(bounds)
            else:
                own.setdefault(index, bounds)
        elif index in ids:
            elements.setdefault(index, bounds)
    order = ["marker", "before", "after"]
    made = []
    for index, kind in pseudo.items():
        owner = nodes["parentIndex"][index]
        if owner not in ids or kind not in order:
            continue
        found = pieces.get(index) or ([own[index]] if index in own else [])
        if found:
            made.append((ids[owner], kind, texts.get(index, ""), union(found)))
    made.sort(key=lambda m: (m[0], order.index(m[1])))
    return {ids[i]: elements[i] for i in ids if i in elements}, made


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    browser.add_argument(parser)
    parser.add_argument("--out", default=os.path.join(browser.ROOT, "tests", "GeneratedChromeCases.tsv"), help="the file to write (default: %(default)s)")
    args = parser.parse_args()
    chrome = browser.find_chrome(args.chrome)
    with browser.Server() as server, contextlib.closing(Pipe(chrome)) as pipe:
        url = server.url("tools/conformance/generated/generated.html")
        target = pipe.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        session = pipe.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        pipe.call("Page.navigate", {"url": url}, session)

        def evaluate(expression, of="the page"):
            answer = pipe.call("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True}, session)
            if "exceptionDetails" in answer:
                details = answer["exceptionDetails"]
                sys.exit("%s: %s" % (of, details.get("exception", {}).get("description") or details.get("text", "it threw")))
            return answer["result"].get("value")

        for _ in range(200):
            if evaluate("window.ready === true"):
                break
            time.sleep(0.05)
        else:
            server.check()
            sys.exit("the page never said it was ready")
        agent = evaluate("navigator.userAgent")
        fixtures = evaluate("FIXTURES.map(f => [f[0], BASE + f[1]])")
        lines = [
            "# Chrome's markers, counters and query containers, of the fixtures in tools/conformance/generated/generated.html (#581).",
            "# Written by measure.py; do not edit. Measured by: " + agent,
            "# Device pixel ratio: %d. An empty field is spelled '-'." % SCALE,
            "# case\tname\tsheet (the page's BASE and the fixture's own)",
            "# node\tid\tparent (-1: the root)\ttag\tclasses\ttext\tborder box x,y,w,h",
            "# box\towner id\tmarker, before or after\ttext\tx,y,w,h (the union of its text's boxes)",
        ]
        for k, (name, sheet) in enumerate(fixtures):
            nodes = evaluate("build(%d)" % k, name)
            snapshot = pipe.call("DOMSnapshot.captureSnapshot", {"computedStyles": []}, session)
            rects, boxes = read(snapshot)
            lines.append("\t".join(["case", name, field(sheet)]))
            # One of `display: contents` has no box, which is one of no size here.
            for id, (parent, tag, classes, text) in enumerate(nodes):
                lines.append("\t".join(["node", str(id), str(parent), tag, field(classes), field(text), rect(rects.get(id, [0, 0, 0, 0]))]))
            for owner, kind, text, bounds in boxes:
                lines.append("\t".join(["box", str(owner), kind, field(text), rect(bounds)]))
        server.check()

    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote %d fixtures to %s with %s" % (len(fixtures), os.path.relpath(args.out, browser.ROOT), chrome))


if __name__ == "__main__":
    main()
