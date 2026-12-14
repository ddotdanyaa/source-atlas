import unittest,itertools,random
from guard_pairs import Witnesses
def oracle(a,b):
    if a[0]==b[0]:return None
    if a[1]==b[1]:return 'same_bytes' if a[3]==b[3] else 'same_parameterized'
    return 'same_guard_different_structure' if a[2]==b[2] else 'similar_guard_different_structure'
class Comparisons(unittest.TestCase):
    def compare(self,rows):
        index=Witnesses()
        for row in rows:index.add(row[0],row)
        actual={k for k in index.pairs}
        expected={oracle(x,y) for x,y in itertools.combinations(rows,2)}-{None}
        self.assertEqual(expected,actual)
        for label,(x,y) in index.pairs.items():self.assertEqual(oracle(x,y),label)
    def test_nonpivot(self):
        for rows in itertools.permutations([(0,0,0,1),(1,0,1,2),(2,1,0,3)]):self.compare(rows)
    def test_exhaustive(self):
        universe=list(itertools.product(range(2),repeat=4))
        for rows in itertools.product(universe,repeat=3):self.compare(rows)
    def test_large(self):
        r=random.Random(99)
        for _ in range(300):
            rows=[tuple(r.randrange(4) for _ in range(4)) for i in range(30)]
            self.compare(rows)
