from testlinks import extract,index
src=extract('src/pkg/m.py',b'def foo(): return 42')
test=extract('tests/test_m.py',b'''from pkg.m import foo as f
from .local import bar
def test_x():
    assert f()==42
    assert f()
    x=f()
    assert x==42
    def nested(): f()
    bar()
    assert True, f()
class C:
    async def test_y(self):
        f()
''')
assert [c[6] for c in test[5]]==['comparison','truth','call','call','call']
assert test[5][0][4:6]==['pkg.m','foo']
assert len(index([src])['pkg.m','foo'])==1
assert len(index([src,src])['pkg.m','foo'])==2
assert extract('x.py',b'def !!!')[4]==1
# Deliberate false positive: override of the global binding with a fixture.
assert extract('x.py',b'from a import b\ndef test_override(b):assert b()')[5][0][6]=='truth'
