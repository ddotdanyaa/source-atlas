"""Run two local analyzers on identical bytes, never execute donor code."""
from collections import Counter
import json
def compare(before,after):
    a,b=(Counter(json.dumps(row,sort_keys=True) for row in rows) for rows in (before,after))
    return dict(added=list(map(json.loads,(b-a).elements())),lost=list(map(json.loads,(a-b).elements())))

def main():
    import behavior,baseline,hashlib,zipfile,tempfile,urllib.request,atlas
    from pathlib import Path
    from importlib.metadata import version
    line,=[v for v in Path('corpus.txt').read_text().splitlines() if v.split()[1]=='maxritter/qualitylayer']
    host,repo,rev=line.split()
    assert host=='github.com' and rev=='d5f8c1c3e2852dd070fe5900bb21641816d069ed'
    stats=Counter()
    with tempfile.TemporaryFile() as raw:
        with urllib.request.urlopen(f'https://codeload.github.com/{repo}/zip/{rev}',timeout=90) as r:
            while chunk:=r.read(262144):
                raw.write(chunk)
                if raw.tell()>2**31:raise ValueError('compressed size')
        raw.seek(0)
        z=zipfile.ZipFile(raw)
        assert z.comment.decode()==rev
        seen=set()
        with open('paired.jsonl','w') as f:
            for x in z.infolist():
                if x.is_dir():continue
                path=x.filename.partition('/')[2]
                assert path and path not in seen
                seen.add(path)
                if Path(path).suffix not in behavior.grammar:continue
                entry=dict(path=path,size=x.file_size)
                if x.file_size>750000:
                    entry['skip']='file_size'
                    stats['skip']+=1
                else:
                    stats['bytes']+=x.file_size
                    if stats['bytes']>512*1024**2:raise ValueError('expanded size')
                    data=z.read(x)
                    reason=atlas.opaque(data)
                    if reason:
                        entry.update(skip=reason,digest=hashlib.sha256(data).hexdigest())
                        stats['skip']+=1
                        stats[reason]+=1
                        print(json.dumps(entry),file=f)
                        continue
                    a,b=[m.extract(path,data) for m in (baseline,behavior)]
                    assert a[1]==b[1]==hashlib.sha256(data).hexdigest() and a[3:5]==b[3:5]
                    entry.update(digest=b[1],parse_error=b[4],old=len(a[5]),new=len(b[5]),**compare(a[5],b[5]))
                    stats.update(read=1,errors=b[4],old=len(a[5]),new=len(b[5]),added=len(entry['added']),lost=len(entry['lost']))
                print(json.dumps(entry),file=f)
    assert len(seen)==9349 and stats['read']+stats['skip']==6130
    report=dict(source=line,files=len(seen),counts=stats,versions={p:version(p) for p in ['tree-sitter','tree-sitter-typescript','tree-sitter-javascript']})
    Path('paired.json').write_text(json.dumps(report,indent=2))
    print(report)
    assert not stats['lost']
if __name__=='__main__':main()

