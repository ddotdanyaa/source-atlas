"""Locate conditional exits from loops in functions ending with literal True."""
import ast, sys, json, zipfile, collections
from pathlib import Path
import atlas
from bindings import digest

def exhausted(loop):
    if not loop.orelse:
        return None
    body=loop.orelse
    tail=body[-1]
    kind=type(tail).__name__
    if isinstance(tail,ast.Return) and isinstance(tail.value,ast.Constant):
        if type(tail.value.value) is bool:
            kind='return_true' if tail.value.value else 'return_false'
    return dict(first=body[0].lineno,last=tail.end_lineno,tail=kind,
                syntax=digest(ast.dump(ast.Module(body=body,type_ignores=[])).encode()))

def extract(path,data):
    r=[path,digest(data),False,0,0,[],0]
    if b'break' not in data or b'True' not in data:return r
    try:
        tree=ast.parse(data)
        for f in ast.walk(tree):
            if not isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
            r[3]+=1
            last=f.body[-1]
            if not (isinstance(last,ast.Return) and isinstance(last.value,ast.Constant) and last.value.value is True):continue
            for i,loop in enumerate(f.body):
                if not isinstance(loop,(ast.For,ast.While,ast.AsyncFor)):continue
                for cond in loop.body:
                    if not isinstance(cond,ast.If) or not isinstance(cond.body[-1],ast.Break):continue
                    kinds=sorted({type(x).__name__ for x in ast.walk(cond.test) if isinstance(x,ast.cmpop)})
                    follow=[type(x).__name__ for x in f.body[i+1:-1]]
                    r[5].append([f.lineno,loop.lineno,cond.lineno,cond.body[-1].lineno,last.lineno,kinds,follow,exhausted(loop)])
        r[6]=len(r[5])
    except (ValueError,TypeError,SyntaxError,RecursionError,OverflowError,UnicodeError):
        r[4:]=[1,[],0]
    return r

def main(analyze=extract, corpus='guard_order.txt', metric='conditional_loop_exits', description=None):
    atlas.EXT={'.py'}
    atlas.CORPUS=corpus
    atlas.SHARDS=12
    atlas.LIMIT_MB=2048
    atlas.SOURCE_BYTES=900000000
    atlas.SOURCE_SECONDS=1200
    atlas.DOWNLOAD_TIMEOUT=240
    atlas.analyze=analyze
    lines=Path(atlas.CORPUS).read_text().splitlines()
    full=Path('corpus.txt').read_text().splitlines()
    if corpus=='guard_order.txt':assert sorted(lines)==sorted(full)
    else:assert lines and len(lines)==len(set(lines)) and set(lines)<=set(full)
    atlas.main()
    out=Path('out')
    if sys.argv[1]!='merge':
        i=int(sys.argv[1])
        rows=map(json.loads,(out/f'summary-{i}.jsonl').read_text().splitlines())
        with (out/f'exits-{i}.jsonl').open('w') as dst:
            for meta,line in zip(rows,lines[i::atlas.SHARDS],strict=True):
                assert [meta[k] for k in ('host','repo','sha')]==line.split()
                if meta['status']=='error':continue
                dst.write((out/(digest(line.encode())+'.jsonl')).read_text())
        return
    report=json.loads(Path('report.json').read_text())
    counts=collections.Counter()
    with zipfile.ZipFile('exits.zip','w',zipfile.ZIP_DEFLATED) as z:
        for i in range(atlas.SHARDS):
            src=out/f'exits-{i}.jsonl'
            expected={tuple(x.split()[1:]) for x in lines[i::atlas.SHARDS]}
            for raw in src.read_text().splitlines():
                repo,rev,path,sha,_,_,errors,items,count=json.loads(raw)
                assert (repo,rev) in expected and not errors and count==len(items)
                for a,b,c,e,f,k,tail,other in items:
                    assert a<b<c<=e<=f and (description or e<f)
                    if analyze is extract and other:
                        counts['loop_else_'+other['tail']]+=1
                    else:
                        counts['intervening_statements']+=bool(tail)
                        counts['direct']+=not tail
            z.write(src,src.name)
    report.update(metric='conditional_loop_exits',counts=counts,limits='Python files with break and True byte markers. Direct if ending in break inside top-level loops before terminal return True. No reachability, intent, or outcome inferred. Definitions counted only after prefilter.')
    assert sum(counts.values())==report['totals']['calls']
    if analyze is extract:
        report['format_version']=2
        report['limits']+=' Loop else classified separately by last statement, lines and AST digest. Path outcomes and callees not resolved.'
    if description:
        report.update(metric=metric,limits=description)
    Path('report.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
