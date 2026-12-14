import atlas,unittest
class TestAtlas(unittest.TestCase):
 def test_candidate(self):
  r=atlas.analyze('file.py',b'def publish(): pass\ndef retry(): publish()')
  self.assertEqual(r[5],[[2,'publish']])
  self.assertEqual(r[2],{'transfer':1,'recovery':2})
 def test_ambiguous(self):
  self.assertEqual(atlas.analyze('x.py',b'def f(): pass\ndef f(): pass\nf()')[5],[])
 def test_invalid(self):
  self.assertEqual(atlas.analyze('x.py',b'def unfinished(')[4],1)
 def test_binary(self):
  self.assertIsNone(atlas.analyze('x.py',b'\0'))

