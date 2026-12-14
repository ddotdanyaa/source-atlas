import init_guards as g
def check(src):
    x=g.extract('fixture.go',b'package a\nfunc test() { '+src+b' }')
    assert x[4]==0,x
    return x
s=b'if result, err := commit(); err != nil { reportFailure(err); return } else { reportSuccess(result); return }'
a=check(s)[5][0]
assert a[-1]==0
assert check(s.replace(b'commit()',b'compute()'))[5][0][4]!=a[4]
assert check(s.replace(b'err',b'issue'))[5][0][4]==a[4]
assert check(s.replace(b'err != nil',b'err != nil && result != nil'))[5][0][-1]==1
assert check(s.replace(b'result, err := commit(); ',b''))[5]==[]
assert check(s.replace(b'reportSuccess(result)',b'reportFailure(result)'))[5][0][5]!=a[5]
print('Go initializer and short condition controls passed')
