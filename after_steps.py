from after_error import extract,checks
from loop_exits import main
import json,sys
from pathlib import Path
def select(path,data):return extract(path,data,True)
def test():
    head='def test_state():\n with pytest.raises(Error):\n  repo.apply(x)\n'
    def info(body):return select('x.py',(head+body).encode())[5][0][-1]
    assert info(' repo.apply(y)\n assert x.read_text()')[2:]==[1,1,True,True,False]
    assert info(' assert x.exists()\n assert x.read_bytes()')[2:]==[1,0,True,False,False]
    assert info(' if b: g()\n assert x.read_bytes()')[2:]==[1,1,True,False,True]
    assert info(' assert x.read_text()')[2:]==[0,0,False,False,False]
if __name__=='__main__':
    checks()
    test()
    if sys.argv[1]!='check':
        main(select,'after_subset.txt','post_exception_steps','First read_text/read_bytes assertion after raises. Count all intervening siblings, non-assert siblings, call presence, overlap with any call name in the with block excluding raises, and branch or loop markers. No inference about effects or runtime ordering.')
        if sys.argv[1]=='merge':
            p=Path('report.json')
            r=json.loads(p.read_text())
            r['counts']={'read_text_or_bytes':r['totals']['calls']}
            p.write_text(json.dumps(r,indent=2))
