"""Cross-check raw entry bytes against GitHub's Git object ID for that path at that commit."""
import collections,hashlib,io,json,re,subprocess,sys,urllib.parse,urllib.request,zipfile
from pathlib import Path
def sha(data):return hashlib.sha256(data).hexdigest()
def oid(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def load(path,digest):
    buf=Path(path).read_bytes()
    assert sha(buf)==digest
    return zipfile.ZipFile(io.BytesIO(buf))
def check(row,idx):
    p,s,f=row['repo'],row['rev'],row['target']
    assert re.fullmatch(r'[\w.-]+/[\w.-]+',p) and re.fullmatch('[0-9a-f]{40}',s)
    assert not f.startswith('/') and '..' not in f.split('/') and '\\' not in f
    q=urllib.parse.quote(f)
    rec=dict(repo=p,rev=s,path=f,manifest=row['path'],expected=row.get('entry_sha'),indexed=idx.get(f,[None])[0])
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
        ok=rec['observed']==rec['expected'] and rec['computed_oid']==rec['git_oid'] and len(b)==x['size']
        if f in idx:ok=ok and rec['indexed']==rec['observed']
        return dict(rec,state='matched' if ok else 'difference')
    except Exception as e:
        return dict(rec,state=type(e).__name__,http=getattr(e,'code',None))
def main():
    src=load('out.zip','3df50825ff7df00e4d38a11a9ef057a6552c8cf58d1be785b288f78d3376577b')
    idx=load('files.zip','450a0829360d7ee91a7b7951b6cd013b431f67cd43bacde0dc7eabc85d72bc98')
    data=zipfile.ZipFile(io.BytesIO(idx.read('index.zip')))
    rows=[r for r in map(json.loads,src.read('entries.jsonl').splitlines()) if r.get('target')]
    assert len(rows)==len({(r['repo'],r['rev'],r['target']) for r in rows})==55
    stats=collections.Counter()
    with Path('blobs.jsonl').open('w') as stream:
        for r in rows:
            key=sha(('github.com '+r['repo']+' '+r['rev']).encode())
            result=check(r,json.loads(data.read(key)))
            stats[result['state']]+=1
            print(json.dumps(result),file=stream,flush=True)
    print(stats)
    assert stats['matched']==54 and stats['metadata_404']==1
if __name__=='__main__':
    assert oid(b'')=='e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'
    if 'check' not in sys.argv:main()
