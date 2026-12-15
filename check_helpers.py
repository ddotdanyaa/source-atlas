from helpers import candidates
def check(t,helper='def h(x): return x>0',sep='\n'):
    b=(t+'\n'+helper).replace('\n',sep).encode()
    return candidates('test.py',b)
caller='def f(x): return h(x)'
a=check(caller)
b=check(caller,'def h(x): return x>=0')
assert a[6]==b[6]==1 and a[5][0][:-1]==b[5][0][:-1] and a[5][0][-1]!=b[5][0][-1]
assert a[5]==check(caller,sep='\r\n')[5]==check(caller,'def h(x): return x > 0')[5]
for text in ['def f(h): return h(0)','def f(): return lambda:h(0)','def f(): return [h(x) for x in []]','def f(): return o.h(0)','def f():\n def nested():return h(0)','def h(x): return h(0)','def f():\n h=g\n return h(0)']:
    assert check(text)[4:]==[0,[],0]
assert check('def broken')[4:]==[1,[],0]
assert check('@dec\nasync def f(x): return await h(x)')[5][0][4]==[2,3,3]

