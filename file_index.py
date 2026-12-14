"""Path, file digest, and LF count for cross-revision citation checks. No extracted source."""
import hashlib,json,sys,sqlite3,zipfile
from pathlib import Path
import atlas
def extract(path,data):
    if not data or b'\x00' in data:return
    n=data.count(b'\n')+int(bool(data) and not data.endswith(b'\n'))
    return [path,hashlib.sha256(data).hexdigest(),len(data),n,0,[],0]
def configure():
    atlas.CORPUS='guard_order.txt';atlas.SHARDS=12;atlas.LIMIT_MB=2048
    atlas.SOURCE_BYTES=900000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT.update('.json .jsonl .yaml .yml .md .mdx .rst .sql .mjs .cjs .vue .svelte .html .htm .tsx .jsx .css .cpp .cc .cxx .h .hpp .ipynb .r .R .scala .clj .ex .exs .xml .swift .dart .toml .txt .ini .kt .kts .fs .sh .bash .ps1 .gradle .groovy .cfg .properties .proto .csproj .lua .jl .pl .zig .bzl .graphql .qmd .erb .tf .cs .m .hs .rs .ts .js'.split())
    atlas.EXT.add('')
    atlas.analyze=extract
def batch(i):
    out=Path('out')
    summary=out/f'summary-{i}.jsonl'
    rows=list(map(json.loads,summary.open()))
    lines=Path(atlas.CORPUS).read_text().splitlines()[i::atlas.SHARDS]
    assert len(rows)==len(lines)
    with zipfile.ZipFile(out/f'entries-{i}.zip','w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for j,(meta,line) in enumerate(zip(rows,lines)):
            assert line==' '.join([meta['host'],meta['repo'],meta['sha']])
            if meta['status']=='error' and '429' not in meta.get('reason',''):
                retry=atlas.scan(line)
                retry['previous_status']=meta['status']
                rows[j]=meta=retry
            if meta['status']=='error':continue
            key=hashlib.sha256(line.encode()).hexdigest()
            with (out/(key+'.jsonl')).open() as f:
                files={}
                for repo,sha,p,digest,size,n,*_ in map(json.loads,f):
                    assert repo==meta['repo'] and sha==meta['sha'] and p not in files
                    files[p]=(digest,n,size)
            assert len(files)==meta['read']
            z.writestr(key,json.dumps(files,separators=(',',':')))
    summary.write_text(''.join(json.dumps(m)+'\n' for m in rows))
def combine():
    r=json.loads(Path('report.json').read_text())
    db=sqlite3.connect('grouping.db')
    db.execute('create table lines(d blob,rev int,size int)')
    db.execute('pragma temp_store=FILE')
    seen=set();total=0
    with zipfile.ZipFile('index.zip','w',zipfile.ZIP_DEFLATED,compresslevel=1) as dest:
        for p in Path('out').glob('entries-*.zip'):
            with zipfile.ZipFile(p) as z:
                for key in z.namelist():
                    assert key not in seen
                    seen.add(key)
                    data=z.read(key)
                    files=json.loads(data)
                    total+=len(files)
                    db.executemany('insert into lines values(?,?,?)',((bytes.fromhex(h),len(seen),size) for h,n,size in files.values() if size>=256))
                    dest.writestr(key,data)
    result=db.execute('select count(*),sum(n),sum(k>1),sum(case when k>1 then n else 0 end) from (select d,count(*) n,count(distinct rev) k from lines group by d)').fetchone()
    r.update(metric='LF_count_in_definitions',index_revisions=len(seen),indexed_files=total,duplicates_min_256=dict(zip(['digests','files','multi_revision_digests','multi_revision_files'],result)),limitations='Text extension allowlist; excludes NUL, LFS, empty, size or archive skips. Equal bytes do not imply shared provenance or behavior.')
    Path('report.json').write_text(json.dumps(r,indent=2))
    assert total==r['totals']['read'] and len(seen)==r['expected']
if __name__=='__main__':
    configure()
    assert sorted(Path(atlas.CORPUS).read_text().splitlines())==sorted(Path('corpus.txt').read_text().splitlines())
    atlas.main()
    if sys.argv[1]=='merge':combine()
    else:batch(int(sys.argv[1]))
