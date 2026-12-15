"""Static candidates: identical Python functions, different module numeric settings."""
import ast,collections,hashlib,json,symtable,sys,zipfile
from pathlib import Path
import atlas
def digest(b):return hashlib.sha256(b).hexdigest()
def extract(path,data):
    if b'\0' in data:return
    result=[path,digest(data),False,0,0,[],0]
    try:
        tree=ast.parse(data)
        defs=(ast.FunctionDef,ast.AsyncFunctionDef)
        funcs=[n for n in tree.body if isinstance(n,defs)]
        result[3]=len(funcs)
        constants={}
        repeated=set()
        for n in tree.body:
            if isinstance(n,ast.Assign) and len(n.targets)==1:t=n.targets[0]
            elif isinstance(n,ast.AnnAssign):t=n.target
            else:continue
            if not isinstance(t,ast.Name):continue
            if t.id in constants:repeated.add(t.id)
            val=n.value
            if isinstance(val,ast.Constant) and type(val.value) in (int,float,bool):
                constants[t.id]=(n.lineno,digest(ast.dump(val).encode()))
            else:constants[t.id]=None
        candidates={k:v for k,v in constants.items() if v and k not in repeated}
        if not candidates or not funcs:return result
        scopes={(s.get_name(),s.get_lineno()):s for s in symtable.symtable(data,'candidate.py','exec').get_children()}
        lines=data.replace(b'\r\n',b'\n').replace(b'\r',b'\n').split(b'\n')
        items=[]
        for f in funcs:
            scope=scopes.get((f.name,f.lineno))
            if not scope:continue
            refs={s.get_name() for s in scope.get_symbols() if s.is_global() and s.is_referenced() and not s.is_assigned() and s.get_name() in candidates}
            if not refs:continue
            start=min([f.lineno]+[x.lineno for x in f.decorator_list])
            body=digest(b'\n'.join(lines[start-1:f.end_lineno]))
            for name in sorted(refs):
                line,setting=candidates[name]
                items.append([start,f.end_lineno,body,digest(name.encode()),line,setting])
        result[5]=items;result[6]=len(items)
    except (ValueError,TypeError,SyntaxError,RecursionError,OverflowError,UnicodeError):result[4]=1
    return result
def run(analyzer=extract, metric='module_numeric_references',
        corpus='guard_order.txt',
        limits='Top-level Python functions and direct literal numeric module assignments only. LF normalized. Global scope classification cannot prove runtime binding or reachability. Errors and no Python reported separately.'):
    atlas.EXT={'.py'};atlas.CORPUS=corpus;atlas.SHARDS=12
    atlas.LIMIT_MB=2048;atlas.SOURCE_BYTES=900000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.analyze=analyzer
    lines=Path(atlas.CORPUS).read_text().splitlines()
    full=Path('corpus.txt').read_text().splitlines()
    if corpus=='guard_order.txt':assert sorted(lines)==sorted(full)
    else:assert len(set(lines))==len(lines) and set(lines)<=set(full)
    atlas.main()
    out=Path('out')
    if sys.argv[1]!='merge':
        i=int(sys.argv[1])
        summary=out/f'summary-{i}.jsonl'
        rows=list(map(json.loads,summary.read_text().splitlines()))
        with (out/f'bindings-{i}.jsonl').open('w') as dst:
            for meta,line in zip(rows,lines[i::atlas.SHARDS],strict=True):
                assert [meta[k] for k in ('host','repo','sha')]==line.split()
                if meta['status']=='error':continue
                with (out/(digest(line.encode())+'.jsonl')).open() as src:
                    for raw in src:dst.write(raw)
        return
    report=json.loads(Path('report.json').read_text())
    groups=collections.defaultdict(list)
    for i in range(atlas.SHARDS):
        inputs=set(tuple(x.split()[1:]) for x in lines[i::atlas.SHARDS])
        for r in map(json.loads,(out/f'bindings-{i}.jsonl').read_text().splitlines()):
            repo,sha,p,h,_,_,errors,items,count=r
            assert not errors and len(items)==count and (repo,sha) in inputs
            for a,b,body,key,line,setting in items:
                groups[body,key].append([repo,sha,p,h,a,b,line,setting])
    changes=[(k,v) for k,v in groups.items() if len({x[-1] for x in v})>1]
    report.update(metric=metric,groups=len(groups),different_bindings=len(changes),
                  different_across_revisions=sum(len({tuple(x[:2]) for x in v})>1 for k,v in changes),
                  limits=limits)
    with zipfile.ZipFile('changes.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('groups.jsonl',''.join(json.dumps([k,v])+'\n' for k,v in sorted(changes)))
    Path('report.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':run()
