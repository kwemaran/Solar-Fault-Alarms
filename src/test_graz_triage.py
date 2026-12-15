"""Guard the distinction between fewer flagged bins and fewer opened reviews."""
import unittest

import pandas as pd

from src.graz_triage import episodes


class ReviewCountTest(unittest.TestCase):
    def test_current_bin_filter_can_split_a_run(self):
        rolling = pd.Series([False, True, True, True, False])
        latest = pd.Series([True, True, False, True, True])
        self.assertEqual([list(i) for i in episodes(rolling)], [[1, 2, 3]])
        self.assertEqual([list(i) for i in episodes(rolling & latest)], [[1], [3]])

    def test_no_flags(self):
        self.assertEqual(list(episodes(pd.Series([False, False]))), [])
