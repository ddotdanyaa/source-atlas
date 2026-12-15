"""Static Python test readback hints. Selection is syntactic, not a coverage claim."""
import ast,sys,json,collections,re
from pathlib import Path
from bindings import digest
from loop_exits import main
states={'status','state','phase','succeeded','completed','done','success','is_completed','status_code'}
content={'output','outputs','text','data','content','payload','result','results','body','answer','messages','artifacts','value','response'}
def fields(stmt,name):
    for x in ast.walk(stmt.test):
        if isinstance(x,(ast.Attribute,ast.Subscript)) and isinstance(x.value,ast.Name) and x.value.id==name:
            if isinstance(x,ast.Attribute):yield x.attr
            elif isinstance(x.slice,ast.Constant) and isinstance(x.slice.value,str):yield x.slice.value
def cases(f):
    for i,stmt in enumerate(f.body):
        if not isinstance(stmt,ast.Assign) or len(stmt.targets)!=1 or not isinstance(stmt.targets[0],ast.Name):continue
        name=stmt.targets[0].id
        if not isinstance(stmt.value,(ast.Call,ast.Await)):continue
        call=stmt.value.value if isinstance(stmt.value,ast.Await) else stmt.value
        if not isinstance(call,ast.Call):continue
        target=call.func
        method=target.attr if isinstance(target,ast.Attribute) else getattr(target,'id','')
        if not re.match(r'^(get|fetch|read|load|retrieve|find|refresh)(_|$)',method):continue
        seen=[];payload=[];attrs=set()
        for other in f.body[i+1:]:
            if any(isinstance(n,ast.Name) and n.id==name and isinstance(n.ctx,(ast.Store,ast.Del)) for n in ast.walk(other)):break
            if not isinstance(other,ast.Assert):continue
            use=set(fields(other,name))
            if use&states:seen.append(other.lineno)
            if use&content:payload.append(other.lineno)
            attrs.update(use&states)
        if seen and stmt.lineno<seen[0]:
            yield [f.lineno,stmt.lineno,seen[0],seen[-1],f.end_lineno,sorted(attrs),payload,method]
def extract(path,data):
    r=[path,digest(data),False,0,0,[],0]
    if b'assert' not in data or b'test' not in data:return r
    try:
        for f in ast.walk(ast.parse(data)):
            if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)) and f.name.startswith('test'):
                r[3]+=1
                r[5].extend(cases(f))
        r[6]=len(r[5])
    except (ValueError,TypeError,SyntaxError,RecursionError,OverflowError,UnicodeError):
        r[4:]=[1,[],0]
    return r
def checks():
    head='async def test_x():\n x=await db.get_run()\n'
    def hits(body):return extract('x.py',(head+body).encode())[5]
    assert hits(' assert x and x.status == 1')[0][6]==[]
    assert hits(' assert x.state\n assert x["data"]')[0][6]==[4]
    assert hits(' assert x.state\n x=other\n assert x.content')[0][6]==[]
    assert not hits(' assert y.state')
    assert not hits(' x=other\n assert x.phase')
    assert not hits(' if x:\n  assert x.status')
    assert hits(' assert x.content and x.completed')[0][6]==[3]
if __name__=='__main__':
    checks()
    if sys.argv[1]!='check':
        main(extract,'python_subset.txt','test_readback','Direct test-body assertions on status-like fields after a read-named call. Same variable until syntactic rebind. Other assertions, helpers, aliases, intent, execution and object identity unknown. No quality grading.')
        if sys.argv[1]=='merge':
            f=Path('report.json')
            r=json.loads(f.read_text())
            c=r['counts']
            r['counts']={'with_payload_marker':c.get('intervening_statements',0),'without_payload_marker':c.get('direct',0)}
            f.write_text(json.dumps(r,indent=2))
