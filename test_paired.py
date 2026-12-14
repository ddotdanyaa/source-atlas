import unittest
from paired import compare
class Paired(unittest.TestCase):
    def test_equal_counts_can_hide_loss(self):
        diff=compare([['a',1],['a',1]],[['a',1],['a',2]])
        self.assertEqual(diff,dict(added=[['a',2]],lost=[['a',1]]))
    def test_order_does_not_matter(self):
        self.assertEqual(compare([[1],[2]],[[2],[1]]),dict(added=[],lost=[]))

