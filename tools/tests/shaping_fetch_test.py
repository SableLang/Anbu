"""What tools/conformance/shaping/fetch.py reads of a case."""

import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("shaping_fetch", os.path.join(HERE, "..", "conformance", "shaping", "fetch.py"))
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)


class CodePoints(unittest.TestCase):
    def test_with_and_without_the_prefix(self):
        self.assertEqual(fetch.code_points("U+0041,U+1F636"), [0x41, 0x1F636])
        # emoji-clusters.tests writes none: every digit counts.
        self.assertEqual(fetch.code_points("1F636,200D,FE0F"), [0x1F636, 0x200D, 0xFE0F])


if __name__ == "__main__":
    unittest.main()
