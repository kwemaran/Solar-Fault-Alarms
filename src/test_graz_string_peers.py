import unittest

import pandas as pd

from src.graz_string_peers import confirm, peer_ratios


class TestStringPeers(unittest.TestCase):
    def test_global_dim_and_local_loss(self):
        power = pd.DataFrame([[100, 100, 100, 100], [50, 50, 50, 50],
                              [50, 50, 50, 40]], columns=list("ABCD"))
        ratios = peer_ratios(power)
        self.assertTrue(ratios.iloc[:2].eq(1).all().all())
        self.assertAlmostEqual(ratios.iloc[2].D, .8)
        self.assertTrue(ratios.iloc[2, :3].eq(1).all())

    def test_channel_switch_gap_and_strict_cutoff(self):
        pairs = pd.DataFrame({"A": [.8, .8, .90, .8, None, .8, .8, .8],
                              "B": [1, 1, .8, 1, 1, 1, 1, 1]})
        self.assertEqual(confirm(pairs).any(axis=1).tolist(), [False]*7 + [True])

    def test_missing_or_dark_peer_baseline(self):
        power = pd.DataFrame([[10, 10, None, 10], [10, 0, 0, 0]])
        self.assertTrue(peer_ratios(power)[0].isna().all())
