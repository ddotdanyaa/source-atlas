import io, unittest, zipfile, json
from inventory import index, references

class InventoryTest(unittest.TestCase):
    def test_links(self):
        src='https://github.com/x/a.git\nhttps://github.com/X/A/tree/main\nhttps://github.com/x/b?q=1'
        self.assertEqual(list(references(src)),[('x/a',1),('x/a',2),('x/b',3)])
        self.assertEqual(list(references('https://github.com.bad/x/y')),[])
    def test_types(self):
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w') as f:
            f.writestr('x/dir/','')
            f.writestr('x/README.md','https://github.com/hello/world')
            f.writestr('x/s/SKILL.md','# Skill')
            f.writestr('x/test.ipynb',json.dumps({'cells':[{'cell_type':'code','source':['raise Exception()']},{'cell_type':'markdown'}]}))
            f.writestr('x/nested.zip',b'not extracted')
            f.writestr('x/large.py',b' '*800000)
            f.writestr('x/.github/workflows/test.yml','name: CI')
        with zipfile.ZipFile(raw) as z:
            files=list(index(z))
        self.assertEqual(len(files),6)
        self.assertEqual([x['kind'] for x in files],['doc','skill','notebook','archive','source','workflow'])
        self.assertEqual(files[2]['code_cells'],1)
        self.assertEqual(files[0]['refs'],[('hello/world',1)])
        self.assertNotIn('refs',files[3])
        self.assertEqual(files[4]['bytes'],800000)

