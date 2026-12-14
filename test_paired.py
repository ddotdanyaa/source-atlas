import unittest
from paired import compare
class Paired(unittest.TestCase):
    def test_encrypted_not_counted_as_parsed(self):
        import atlas
        self.assertEqual(atlas.opaque(b'\x00GITCRYPT\x00abc'),'gitcrypt')
        self.assertIsNone(atlas.opaque(b'// GITCRYPT'))
        self.assertIsNone(atlas.opaque(b'let x = 1;'))
        self.assertEqual(atlas.opaque(b'version https://git-lfs.github.com/spec/v1\noid sha256:'+b'0'*64+b'\nsize 33\n'),'lfs_pointer')
        self.assertIsNone(atlas.opaque(b'version https://git-lfs.github.com/spec/v1\njust docs'))
    def test_equal_counts_can_hide_loss(self):
        diff=compare([['a',1],['a',1]],[['a',1],['a',2]])
        self.assertEqual(diff,dict(added=[['a',2]],lost=[['a',1]]))
    def test_order_does_not_matter(self):
        self.assertEqual(compare([[1],[2]],[[2],[1]]),dict(added=[],lost=[]))

