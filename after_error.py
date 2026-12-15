"""Locate explicit checks of saved data after expected exceptions in Python tests."""
import ast,sys,json
from pathlib import Path
from bindings import digest
from loop_exits import main

def method(node):
    if not isinstance(node,ast.Call):return ''
    return getattr(node.func,'attr',getattr(node.func,'id',''))

def cases(f,detail=False):
    for i,stmt in enumerate(f.body):
        if not isinstance(stmt,(ast.With,ast.AsyncWith)):continue
        if not any(method(x.context_expr) in ('raises','assertRaises','assertRaisesRegex') for x in stmt.items):continue
        tail=[]
        for s in f.body[i+1:]:
            if isinstance(s,(ast.With,ast.AsyncWith,ast.Try,ast.Return,ast.Raise)):break
            if isinstance(s,ast.Assert):tail.append(s)
        if not tail:continue
        reads=sorted({method(n) for t in tail for n in ast.walk(t.test)} & {
            'read_text','read_bytes','read','exists','is_file','is_dir','get_run','get_task',
            'get_state','read_flow_run','get_result','read_task_run','load','load_file'})
        info=len(tail)
        if detail:
            if not set(reads)&{'read_bytes','read_text'}:continue
            test=next(t for t in tail if any(method(n) in ('read_text','read_bytes') for n in ast.walk(t.test)))
            before=f.body[i+1:f.body.index(test)]
            names={method(n) for n in ast.walk(stmt) if method(n)}-{'raises','assertRaises','assertRaisesRegex'}
            other={method(n) for s in before for n in ast.walk(s) if method(n)}
            info=[len(tail),test.lineno,len(before),sum(not isinstance(s,ast.Assert) for s in before),
                  bool(other),bool(names&other),any(isinstance(s,(ast.For,ast.AsyncFor,ast.If,ast.While,ast.Match)) for s in before)]
        yield [f.lineno,stmt.lineno,tail[0].lineno,tail[-1].lineno,f.end_lineno,stmt.end_lineno,reads,info]

def extract(path,data,detail=False):
    r=[path,digest(data),False,0,0,[],0]
    if b'assert' not in data or (b'raises' not in data and b'assertRaises' not in data):return r
    try:
        for f in ast.walk(ast.parse(data)):
            if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)) and f.name.startswith('test'):
                r[3]+=1
                r[5].extend(cases(f,detail))
        r[6]=len(r[5])
    except (ValueError,TypeError,SyntaxError,RecursionError,OverflowError,UnicodeError):
        r[4:]=[1,[],0]
    return r

def checks():
    head='def test_x():\n with pytest.raises(ValueError):\n  save()\n'
    def hits(body):return extract('x.py',(head+body).encode())[5]
    assert hits(' assert x.read_text() == old')[0][6]==['read_text']
    assert hits(' assert x.exists()\n assert x.is_file()')[0][6]==['exists','is_file']
    assert not hits('  assert x.exists()')
    assert not hits(' return\n assert x.is_file()')
    assert hits(' with pytest.raises(KeyError):\n  x()\n assert y')[0][1]==4
    assert hits(' assert error.value')[0][6]==[]
if __name__=='__main__':
    checks()
    if sys.argv[1]!='check':
        main(extract,'python_subset.txt','post_exception_assertions','Direct test-body assertions after raises blocks before a sibling with, try, return or raise. Read-like calls inside assertion only. No relation, execution, reachability, actual data or rollback implied.')
        if sys.argv[1]=='merge':
            p=Path('report.json')
            r=json.loads(p.read_text())
            c=r['counts']
            r['counts']={'with_read_name':c.get('intervening_statements',0),'other':c.get('direct',0)}
            p.write_text(json.dumps(r,indent=2))
