"""Lexical relationship between recorded from-import calls and importorskip."""
import ast,collections,hashlib,json,sys
from pathlib import Path
import atlas
FUN=(ast.FunctionDef,ast.AsyncFunctionDef)
def markers(root):
    todo=[(root,('module',1),False)]
    hits=[]
    while todo:
        n,scope,guard=todo.pop()
        if isinstance(n,ast.Call):
            f=n.func
            direct=isinstance(f,ast.Attribute) and f.attr=='importorskip' and isinstance(f.value,ast.Name) and f.value.id=='pytest'
            if direct or (isinstance(f,ast.Name) and f.id=='importorskip'):
                hits.append([n.lineno,*scope,guard,direct])
        if isinstance(n,FUN+(ast.ClassDef,ast.Lambda)):
            if isinstance(n,ast.Lambda):
                todo.append((n.body,('lambda',n.lineno),False))
                todo.append((n.args,scope,guard))
            else:
                for x in ast.iter_child_nodes(n):
                    if x in n.body:todo.append((x,('class' if isinstance(n,ast.ClassDef) else 'function',n.lineno),False))
                    else:todo.append((x,scope,guard))
            continue
        guard=guard or isinstance(n,(ast.If,ast.Try,ast.TryStar,ast.For,ast.While,ast.With,ast.BoolOp,ast.IfExp,ast.Match,ast.comprehension))
        todo.extend((x,scope,guard) for x in ast.iter_child_nodes(n))
    return sorted(hits)
def extract(path,data):
    if b'importorskip' not in data:return
    try:rows=markers(ast.parse(data))
    except (SyntaxError,ValueError,RecursionError,OverflowError):return [path,'',[],0,1,[],0]
    return [path,hashlib.sha256(data).hexdigest(),[],0,0,rows,len(rows)]
def describe(c,rows):
    types=set()
    for line,scope,start,guard,direct in rows:
        if scope=='module':label='module'
        elif scope=='function' and start==c[0]:
            label='same_'+('before' if line<c[1] else 'after' if line>c[2] else 'overlap')
        elif scope=='function':label='different_function'
        else:label=scope
        types.add(label)
    return sorted(types)
def merge(expected):
    idx={}
    for p in Path('out').glob('markers-*.jsonl'):
        for r,s,path,h,_,_,_,rows,_ in map(json.loads,p.open()):
            idx[r,s,path,h]=rows
    counts=collections.Counter()
    with open('comparison.jsonl','w') as f:
        for p in sorted(Path('calls').rglob('links-*.jsonl')):
            for r,s,path,h,c,n,t in map(json.loads,p.open()):
                if (r,s) not in expected or n!=1 or c[6]=='call':continue
                if not (Path(path).name.startswith('test_') or path.endswith('_test.py')):continue
                rows=idx.get((r,s,path,h))
                if not rows:continue
                print(json.dumps([r,s,path,h,c,t,rows,describe(c,rows)]),file=f)
                counts[r,s]+=1
    delta=[[r,s,num,counts[r,s]] for (r,s),num in expected.items() if counts[r,s]!=num]
    Path('delta.json').write_text(json.dumps(delta))
    print(sum(expected.values()),sum(counts.values()),len(delta))
if __name__=='__main__':
    expected={(r,s):m['dependency_file'] for r,s,m in map(json.loads,Path('profile/counts.jsonl').open()) if m.get('dependency_file')}
    lines=[x for x in Path('guard_order.txt').read_text().splitlines() if tuple(x.split()[1:]) in expected]
    assert len(lines)==len(expected)==115
    Path('focus.txt').write_text('\n'.join(lines)+'\n')
    atlas.CORPUS='focus.txt';atlas.SHARDS=8;atlas.LIMIT_MB=2048
    atlas.SOURCE_BYTES=768000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT={'.py'};atlas.analyze=extract
    atlas.main()
    if sys.argv[1]=='merge':merge(expected)
    else:
        with open('out/markers-'+sys.argv[1]+'.jsonl','w') as out:
            for x in lines[int(sys.argv[1])::8]:
                p=Path('out')/(hashlib.sha256(x.encode()).hexdigest()+'.jsonl')
                if p.exists():
                    for row in p.open():out.write(row)
