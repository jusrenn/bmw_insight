import unittest
from bmw_insight.status_bits import flags, matches, meaning


class Status(unittest.TestCase):
    def test_masks(self):
        for n in range(256):
            self.assertEqual(len(flags(n)), n.bit_count())
            for index, mask in [(0,1), (2,4), (3,8), (4,80)]:
                self.assertEqual(matches(n, index), bool(n & mask))
        for bad in (-1, True, 256):
            with self.assertRaises(ValueError):
                flags(bad)

    def test_scope(self):
        sample = {(3,"A","000001"): ("example", "synthetic")}
        self.assertIn("synthetic", meaning(3,"A","000001",sample))
        for ecu, variant in [(2,"A"), (3,"B"), (3,None)]:
            self.assertNotIn("synthetic", meaning(ecu,variant,"000001",sample))

    def test_absent_bit_is_not_zero(self):
        from bmw_insight.status_bits import count_status
        r = {"dtcs":{1:[], 2:[("ABCDEF",8)]}, "masks":{1:255,2:8}}
        self.assertIsNone(count_status(r,1))
        self.assertEqual(count_status(r,1,1),0)
        self.assertEqual(count_status(r,8),1)
        self.assertIsNone(count_status(r,4,2))
