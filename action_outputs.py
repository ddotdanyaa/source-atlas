"""Static literal comparisons for public action manifests and their entry files.
Read only. No imports from downloaded files. No interpolation or decompression of entry files.
"""
import collections,concurrent.futures,hashlib,io,json,re,sys,urllib.request,urllib.parse,zipfile
from pathlib import Path,PurePosixPath
from receipt_policy import mapping,text
import yaml
import output_transition
def sha(x):return hashlib.sha256(x).hexdigest()
def get(repo,rev,path,limit):
    assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo) and re.fullmatch('[a-f0-9]{40}',rev)
    assert not path.startswith('/') and '..' not in path.split('/') and '\\' not in path
    url=f'https://raw.githubusercontent.com/{repo}/{rev}/'+urllib.parse.quote(path)
    with urllib.request.urlopen(url,timeout=20) as r:
        if urllib.parse.urlsplit(r.geturl()).hostname!='raw.githubusercontent.com':raise ValueError()
        buf=r.read(limit+1)
        if len(buf)>limit:raise OverflowError()
        return buf
def resolve(manifest,entry):
    if not re.fullmatch(r'[\w./-]+\.(?:js|cjs|mjs)',entry) or entry.startswith('/'):raise ValueError()
    parts=list(PurePosixPath(manifest).parent.parts)
    if any(v in ('/','..') for v in parts):raise ValueError()
    for token in entry.split('/'):
        if token in ('','.'):continue
        if token=='..':
            if not parts:raise ValueError()
            parts.pop()
        else:parts.append(token)
    return '/'.join(parts)
def shape(data):
    root=yaml.compose(data,Loader=yaml.BaseLoader)
    if root is None:return 'empty_document'
    if isinstance(root,yaml.SequenceNode):return 'sequence'
    return 'has_runs' if 'runs' in mapping(root) else 'missing_runs'
def parse(data,path='action.yml'):
    if any(isinstance(t,(yaml.tokens.AliasToken,yaml.tokens.AnchorToken)) for t in yaml.scan(data)):raise ValueError()
    m=mapping(yaml.compose(data,Loader=yaml.BaseLoader))
    runs=mapping(m['runs'])
    using=text(runs['using'])
    if not re.fullmatch('node[0-9]+',using):return
    entry=text(runs['main'])
    entry=resolve(path,entry)
    outputs=list(mapping(m['outputs'])) if 'outputs' in m else []
    return using,entry,outputs
def compare(outputs,buf):
    literal=sorted({x.decode('ascii') for x in re.findall(rb"""\bsetOutput\s*\(\s*['"]([a-zA-Z0-9_-]+)['"]\s*,""",buf)})
    return dict(literal=literal,extra=sorted(set(literal)-set(outputs)),missing_name=[x for x in outputs if x.encode() not in buf])
def inspect(job):
    repo,rev,path,digest=job
    out=dict(repo=repo,rev=rev,path=path,digest=digest)
    stage='manifest'
    try:
        buf=get(repo,rev,path,750000)
        assert sha(buf)==digest
        stage='parse'
        out['shape']=shape(buf)
        info=parse(buf,path)
        if not info:return dict(out,state='non_node')
        runtime,entry,outputs=info
        target=entry
        out.update(runtime=runtime,target=target,outputs=outputs)
        stage='entry'
        code=get(repo,rev,target,32000000)
        return dict(out,state='ok',entry_sha=sha(code),size=len(code),**compare(outputs,code))
    except Exception as e:return dict(out,state=stage+'_'+type(e).__name__,http=getattr(e,'code',None))
def control():
    output_transition.check()
    assert [shape(x) for x in [b'# fake',b'- item',b'jobs: {}',b'runs: {}']]==['empty_document','sequence','missing_runs','has_runs']
    data=b"runs: {using: node24, main: './dist/index.js'}\noutputs: {one: {}, two: {}}"
    assert parse(data)==('node24','dist/index.js',['one','two'])
    assert resolve('restore/action.yml','../dist/restore-only/index.js')=='dist/restore-only/index.js'
    assert resolve('a/b/action.yml','../../dist/entry.js')=='dist/entry.js'
    assert parse(b'runs: {using: composite}') is None
    for bad in [data.replace(b'./dist',b'../dist'),data.replace(b'one',b'two'),data.replace(b'./dist',b'/dist')]:
        try:parse(bad)
        except ValueError:pass
        else:raise AssertionError
    assert compare(['one','two'],b"core.setOutput('one', 5); core.setOutput('three', 4)")==dict(literal=['one','three'],extra=['three'],missing_name=['two'])
    assert compare(['one'],b'const x="one"; core.setOutput(x,1)')==dict(literal=[],extra=[],missing_name=[])
def main():
    data=Path('files.zip').read_bytes()
    assert sha(data)=='450a0829360d7ee91a7b7951b6cd013b431f67cd43bacde0dc7eabc85d72bc98'
    index=zipfile.ZipFile(io.BytesIO(zipfile.ZipFile(io.BytesIO(data)).read('index.zip')))
    pins=Path('corpus.txt').read_text().splitlines()
    assert len(set(pins))==len(pins)==len(index.namelist())
    jobs=[]
    for pin in pins:
        host,r,s=pin.split()
        files=json.loads(index.read(sha(pin.encode())))
        for p,(digest,_,_) in files.items():
            if host=='github.com' and PurePosixPath(p).name in ('action.yml','action.yaml'):
                jobs.append((r,s,p,digest))
    cache={}
    old=[]
    previous=Path('previous.zip')
    if previous.exists():
        assert sha(previous.read_bytes())=='cd0848d18cf82905e38283ab03003bd8793eff5eeb1e836abc6a211684de65c1'
        for r in map(json.loads,zipfile.ZipFile(previous).read('entries.jsonl').splitlines()):
            old.append(r)
            if output_transition.reusable(r):
                cache[output_transition.key(r)]=r
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        rows=list(pool.map(lambda j:cache[j] if j in cache else inspect(j),jobs))
    assert len(rows)==len(jobs) and len(rows)>0
    stats=dict(pins=len(pins),manifests=len(rows),projects=len({r['repo'] for r in rows}),states=collections.Counter(r['state'] for r in rows),limits='Indexed GitHub paths only. Main entry file only. Literal patterns can match comments or bundled libraries. Dynamic names, imports, pre and post scripts not resolved. No behavior claims.')
    stats['reused']=sum(j in cache for j in jobs)
    annotated,changes=output_transition.report(old,rows)
    assert changes['origin']['reused']==stats['reused']
    stats.update(changes)
    Path('transitions.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in annotated))
    Path('report.json').write_text(json.dumps(stats,indent=2))
    Path('entries.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    print(stats)
if __name__=='__main__':
    control()
    if 'check' not in sys.argv:main()

