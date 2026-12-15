"""Cross-check raw entry bytes against GitHub's Git object ID for that path at that commit."""
import collections,hashlib,io,json,re,subprocess,sys,urllib.parse,urllib.request,zipfile
from pathlib import Path
def sha(data):return hashlib.sha256(data).hexdigest()
def oid(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def load(path,digest):
    buf=Path(path).read_bytes()
    assert sha(buf)==digest
    return zipfile.ZipFile(io.BytesIO(buf))
def classify(rec):
    if rec['computed_oid']!=rec['git_oid'] or rec['size']!=rec['bytes_read']:return 'difference'
    if rec['indexed'] and rec['observed']!=rec['indexed']:return 'difference'
    if rec['expected'] is None:return 'newly_readable'
    return 'matched' if rec['observed']==rec['expected'] else 'difference'
def key(r):return r['repo'],r['rev'],r['manifest'],r['path']
def summarize(planned,results):
    assert len(planned)==len(set(planned))>0
    assert len(results)==len(planned) and {key(r) for r in results}==set(planned)
    stats=collections.Counter(r['state'] for r in results)
    return dict(counts=stats,rows_complete=True,all_readable=all(
        r['state'] in ('matched','newly_readable') for r in results),
        all_previously_read_matched=all(r['state']=='matched' for r in results if r['expected'] is not None)
            if any(r['expected'] is not None for r in results) else None)
def check(row,idx):
    p,s,f=row['repo'],row['rev'],row['target']
    assert re.fullmatch(r'[\w.-]+/[\w.-]+',p) and re.fullmatch('[0-9a-f]{40}',s)
    assert not f.startswith('/') and '..' not in f.split('/') and '\\' not in f
    q=urllib.parse.quote(f)
    rec=dict(repo=p,rev=s,path=f,manifest=row['path'],expected=row.get('entry_sha'),indexed=idx.get(f,[None])[0],prior_state=row['state'],prior_http=row.get('http'))
    try:
        meta=subprocess.run(['gh','api','-H','Accept: application/vnd.github.object+json',f'repos/{p}/contents/{q}?ref={s}'],capture_output=True,timeout=35)
        if meta.returncode:
            rec['state']='metadata_404' if b'HTTP 404' in meta.stderr else 'metadata_error'
            return rec
        x=json.loads(meta.stdout)
        if x.get('type')!='file' or x.get('path')!=f or x.get('size',0)>32000000:
            return dict(rec,state='metadata_shape')
        rec.update(git_oid=x['sha'],size=x['size'])
        with urllib.request.urlopen(f'https://raw.githubusercontent.com/{p}/{s}/{q}',timeout=30) as resp:
            assert urllib.parse.urlsplit(resp.geturl()).hostname=='raw.githubusercontent.com'
            b=resp.read(32000001)
        rec.update(computed_oid=oid(b),observed=sha(b),bytes_read=len(b))
        return dict(rec,state=classify(rec))
    except Exception as e:
        return dict(rec,state=type(e).__name__,http=getattr(e,'code',None))
def main():
    src=load('out.zip','3df50825ff7df00e4d38a11a9ef057a6552c8cf58d1be785b288f78d3376577b')
    idx=load('files.zip','450a0829360d7ee91a7b7951b6cd013b431f67cd43bacde0dc7eabc85d72bc98')
    data=zipfile.ZipFile(io.BytesIO(idx.read('index.zip')))
    rows=[r for r in map(json.loads,src.read('entries.jsonl').splitlines()) if r.get('target')]
    planned=[(r['repo'],r['rev'],r['path'],r['target']) for r in rows]
    with Path('blobs.jsonl').open('w') as stream:
        for r in rows:
            key=sha(('github.com '+r['repo']+' '+r['rev']).encode())
            result=check(r,json.loads(data.read(key)))
            print(json.dumps(result),file=stream,flush=True)
    buf=Path('blobs.jsonl').read_bytes()
    results=list(map(json.loads,buf.splitlines()))
    summary=summarize(planned,results)
    summary.update(planned=len(planned),sha256=sha(buf),attempted=len(results))
    print(summary)
    Path('blob_summary.json').write_text(json.dumps(summary))
    assert summary['all_previously_read_matched'] is not False
    assert all(r['state'] in ('matched','newly_readable') or
        (r['state']=='metadata_404' and r['prior_http']==404 and r['expected'] is None) for r in results)
if __name__=='__main__':
    assert oid(b'')=='e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'
    x=dict(computed_oid='abc',git_oid='abc',size=1,bytes_read=1,indexed=None,observed='h',expected=None)
    assert classify(x)=='newly_readable' and classify(dict(x,expected='h'))=='matched'
    for k in ('git_oid','bytes_read','expected','indexed'):
        assert classify(dict(x,**{k:'changed'}))=='difference'
    a=dict(repo='p/q',rev='s',manifest='a',path='b',state='matched',expected='h')
    b=dict(a,manifest='c',expected=None,state='newly_readable')
    plan=[key(a),key(b)]
    assert summarize(plan,[a,b])['all_readable']
    assert not summarize(plan,[a,dict(b,state='metadata_404')])['all_readable']
    assert summarize([key(b)],[b])['all_previously_read_matched'] is None
    for case in ([a],[a,a],[a,b,b]):
        try:summarize(plan,case)
        except AssertionError:continue
        raise AssertionError
    if 'check' not in sys.argv:main()
