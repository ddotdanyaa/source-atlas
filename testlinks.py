"""Direct Python test call candidates. Parse only, no imports from the corpus."""
import ast,collections,hashlib,json,sys
from pathlib import Path
import atlas,signals

FUN=(ast.FunctionDef,ast.AsyncFunctionDef)
def extract(path,data):
    digest=hashlib.sha256(data).hexdigest()
    try:
        tree=ast.parse(data)
    except (SyntaxError,ValueError,RecursionError,OverflowError):
        return [path,digest,[],0,1,[],0]
    defs=[];imports=collections.defaultdict(list);tests=[]
    for n in tree.body:
        if isinstance(n,FUN+(ast.ClassDef,)):
            defs.append([n.name,n.lineno,n.end_lineno,type(n).__name__])
            if isinstance(n,ast.ClassDef):
                tests.extend(x for x in n.body if isinstance(x,FUN) and x.name.startswith('test'))
            elif n.name.startswith('test'):tests.append(n)
        if isinstance(n,ast.ImportFrom) and not n.level:
            for a in n.names:
                if a.name!='*':imports[a.asname or a.name].append((n.module,a.name,n.lineno))
    calls=[]
    if imports:
        for t in tests:
            stack=[(x,None) for x in reversed(t.body)]
            while stack:
                x,check=stack.pop()
                if isinstance(x,FUN+(ast.Lambda,ast.ClassDef)):continue
                if isinstance(x,ast.Assert):check=x.test
                if isinstance(x,ast.Call) and isinstance(x.func,ast.Name):
                    for mod,name,line in imports.get(x.func.id,()):
                        kind='call'
                        if x is check:kind='truth'
                        if isinstance(check,ast.Compare) and (x is check.left or x in check.comparators):kind='comparison'
                        calls.append([t.lineno,x.lineno,x.end_lineno,line,mod,name,kind,x.col_offset])
                stack.extend((child,check) for child in ast.iter_child_nodes(x))
    return [path,digest,defs,len(defs),0,sorted(calls),len(calls)]

def index(files):
    by=collections.defaultdict(list)
    for p,digest,defs,*_ in files:
        base=p[:-3].split('/')
        if base[-1]=='__init__':base.pop()
        for i in range(len(base)):
            mod='.'.join(base[i:])
            for name,start,end,kind in defs:
                by[mod,name].append((p,digest,start,end,kind))
    return by

def join(i):
    out=Path('out')
    counts=collections.Counter()
    with (out/f'links-{i}.jsonl').open('w') as f:
        for line in Path('guard_order.txt').read_text().splitlines()[i::20]:
            path=out/(hashlib.sha256(line.encode()).hexdigest()+'.jsonl')
            if not path.exists():continue
            files=[json.loads(x) for x in path.open()]
            by=index([x[2:] for x in files])
            for repo,sha,p,digest,_,_,_,calls,_ in files:
                for c in calls:
                    hits=by[c[4],c[5]]
                    counts[str(min(len(hits),2))]+=1
                    print(json.dumps([repo,sha,p,digest,c,len(hits),hits[0] if len(hits)==1 else None]),file=f)
    print(counts)

def merge():
    counts=collections.Counter();projects=set()
    for path in Path('out').glob('links-*.jsonl'):
        for repo,sha,p,digest,c,n,target in map(json.loads,path.open()):
            assert (n==1)==bool(target)
            counts[min(n,2),c[6]]+=1
            if target:projects.add((repo,sha))
    r=json.loads(Path('report.json').read_text())
    assert sum(counts.values())==r['totals']['calls']
    r.update(metric='test_call_candidates',unique_candidate_projects=len(projects),
        counts=[[*k,v] for k,v in sorted(counts.items())],
        limitations='Top-level absolute from imports and test-prefixed functions/methods only. Module path suffix and name match; 2 means >=2. Shadowing, path, decorators, mocking, reachability, collection and actual outcomes unresolved.')
    Path('report.json').write_text(json.dumps(r,indent=2))

if __name__=='__main__':
    atlas.CORPUS='guard_order.txt';atlas.SHARDS=20;atlas.LIMIT_MB=2048
    assert sorted(Path(atlas.CORPUS).read_text().splitlines())==sorted(Path('corpus.txt').read_text().splitlines())
    atlas.SOURCE_BYTES=768000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT={'.py'};atlas.analyze=extract
    atlas.main()
    if sys.argv[1]=='merge':merge()
    else:join(int(sys.argv[1]))
