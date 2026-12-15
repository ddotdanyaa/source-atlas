"""Cross-revision file identity using a previously published index, no donor execution."""
from pathlib import Path
import collections,json,hashlib,io,zipfile,itertools
def sha(x):return hashlib.sha256(x).hexdigest()
def eligible(path):
    p=path.lower().split('/')
    return not set(p[:-1])&{'vendor','node_modules','third_party','third-party','vendored','dist','build','generated'} and p[-1].rsplit('.',1)[-1] in {'py','js','jsx','ts','tsx','go','rs','cs','rb','java','kt','c','cpp','h','swift','php','scala','vue','svelte','sh','lua','dart','ex','exs','clj','fs','m','jl','r','zig','hs'}
def compare(index,pins):
    seen={}
    totals=collections.Counter()
    rows=[]
    for i,line in enumerate(pins,1):
        key=sha(line.encode())
        if key not in index.NameToInfo:
            rows.append([i,'absent',0,0,0,0]);continue
        files=json.loads(index.read(key))
        valid=[]
        for path,(digest,lines,size) in files.items():
            assert len(digest)==64
            totals['paths']+=1
            if size>=1024 and lines>=10 and eligible(path):
                valid.append(bytes.fromhex(digest))
        unique=set(valid)
        for h in unique:
            if h in seen:
                if isinstance(seen[h],int):seen[h]=[seen[h]]
                seen[h].append(i)
            else:seen[h]=i
        rows.append([i,'indexed',len(files),len(valid),len(unique),0])
    pairs=collections.Counter()
    for val in seen.values():
        if isinstance(val,int):continue
        totals['shared_hashes']+=1
        for i in val:rows[i-1][-1]+=1
        pairs.update(itertools.combinations(val,2))
    totals['distinct_hashes']=len(seen)
    totals['groups']=len(rows)
    totals['absent']=sum(r[1]=='absent' for r in rows)
    totals['eligible_paths']=sum(r[3] for r in rows)
    totals['per_revision_distinct']=sum(r[4] for r in rows)
    totals['per_revision_shared']=sum(r[5] for r in rows)
    totals['pair_incidences']=sum(pairs.values())
    return dict(counts=totals,rows=rows,pairs=[[i,j,n] for (i,j),n in sorted(pairs.items())])
def checks():
    assert eligible('src/test.py') and not eligible('src/vendor/math.py')
    assert not eligible('ui/DIST/index.ts') and not eligible('guide.md')
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for x in 'abc':
            z.writestr(sha(x.encode()),json.dumps({p:[sha(v.encode()),10,n] for p,v,n in [
                ('left.py' if x!='c' else 'vendor/left.py','x',1024),
                ('right.py' if x!='c' else 'right.md','x',1024),
                ('own.rs',x,2048),('tiny.js','z',1023),('dist/min.js','bundle',2000)]}))
    with zipfile.ZipFile(b) as z:
        r=compare(z,list('abcd'))
        assert r['pairs']==[[1,2,1]]
        assert r['rows']==[[1,'indexed',5,3,2,1],[2,'indexed',5,3,2,1],[3,'indexed',5,1,1,0],[4,'absent',0,0,0,0]]
if __name__=='__main__':
    checks()
    buf=Path('files.zip').read_bytes()
    assert sha(buf)=='450a0829360d7ee91a7b7951b6cd013b431f67cd43bacde0dc7eabc85d72bc98'
    pins=Path('corpus.txt').read_text().splitlines()
    assert len(set(pins))==len(pins)==1096
    with zipfile.ZipFile(io.BytesIO(buf)) as z,zipfile.ZipFile(io.BytesIO(z.read('index.zip'))) as index:
        report=compare(index,pins)
    report.update(index=sha(buf),corpus=sha(Path('corpus.txt').read_bytes()),rule='Selected code extensions outside common dependency and build directories, >=1024 bytes and >=10 lines. Not an authorship or semantic classification.')
    print(report['counts'])
    Path('shared.json').write_text(json.dumps(report))
