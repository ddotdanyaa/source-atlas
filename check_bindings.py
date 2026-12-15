from bindings import extract
def rows(s):
    v=extract('example.py',s.encode())
    assert v[4]==0
    return v[5]
a,=rows('n=1\ndef f():return n')
b,=rows('n=2\r\ndef f():return n')
assert a[:5]==b[:5] and a[-1]!=b[-1]
assert not rows('n=1\ndef f(n):return n')
assert not rows('n=1\ndef f():\n n=4\n return n')
assert not rows('n=1\nn=2\ndef f():return n')
assert not rows('n=1\ndef f(n=n):return n')
assert not rows('n=1\ndef f():return "n"')
assert rows('n:int=1\nasync def f():return n')
assert rows('n=1\n@cache\ndef f():return n')[0][2]!=a[2]
assert extract('x.py',b'def ?')[4]==1
