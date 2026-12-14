from controls import extract
def rows(ext,data):
    r=extract('sample.'+ext,data.encode())
    assert r[4]==0
    return r[5]
switch=rows('go','package p\nfunc test(x int){switch x {case 1: a(); case 2: fallthrough; default: return}}')
assert len(switch)==1 and len(switch[0][3])==3
assert 'fallthrough_statement' in str(switch)
assert len(rows('rs','fn f() { match x { Err(e) => fail(e), _ => ok() }; }')[0][3])==2
for ext in ('js','ts'):
    x=rows(ext,'function f(x){switch(x){case 1:case 2:break;default:return 3}}')
    assert len(x[0][3])==3 and 'break_statement' in str(x)
x=rows('py','def f():\n try: work()\n except OSError as err: log(err)\n else: send()\n finally: close()')
assert [r[0] for r in x[0][3]]==['body','except_clause','else_clause','finally_clause']
assert not rows('py','# except Exception: pass\ntext="switch x"')
x=rows('java','class X {void test(){try{work();}catch(Exception e){log(e);}finally{cleanup();}}}')
assert [r[0] for r in x[0][3]]==['body','catch_clause','finally_clause']
assert not rows('py','def test():\n if x: return 1')
assert len(rows('py','def test():\n try: pass\n finally: return 2')[0][3])==2
assert len(rows('py','match v:\n case 1: a()\n case _: b()')[0][3])==2
assert len(rows('java','class X {void test(int x){switch(x){case 1: a(); break; default:b();}}}')[0][3])==2
assert len(rows('ts','try{a()} catch(err){b()}finally{c()}')[0][3])==3
assert rows('go','package p\nfunc test(x int){switch x {\ncase 1:\n return\ndefault:\n return\n}}')[0][3][0][2]==4

