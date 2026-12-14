"""Only fill missing revisions. Reject changed comparison rows, keep the old report."""
import hashlib,json,shutil
from pathlib import Path
import atlas,dependency_location as loc
def main():
    old=Path('old')
    delta=json.loads((old/'delta.json').read_text())
    assert delta and all(count==0 for r,s,expected,count in delta)
    expected={(r,s):m['dependency_file'] for r,s,m in map(json.loads,Path('profile/counts.jsonl').open()) if m.get('dependency_file')}
    lines={tuple(x.split()[1:]):x for x in Path('guard_order.txt').read_text().splitlines()}
    out=Path('out')
    out.mkdir(exist_ok=True)
    for p in (old/'out').glob('markers-*.jsonl'):shutil.copyfile(p,out/p.name)
    atlas.LIMIT_MB=2048;atlas.SOURCE_BYTES=768000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT={'.py'};atlas.analyze=loc.extract
    with open('recovery.jsonl','w') as log:
        for i,(r,s,num,_) in enumerate(delta):
            assert num==expected[r,s]
            line=lines[r,s]
            result=atlas.scan(line)
            print(json.dumps(result),file=log,flush=True)
            assert result['status']!='error',result.get('reason')
            shutil.copyfile(out/(hashlib.sha256(line.encode()).hexdigest()+'.jsonl'),out/f'markers-recovery{i}.jsonl')
    loc.merge(expected)
    assert not json.loads(Path('delta.json').read_text())
    assert set((old/'comparison.jsonl').read_text().splitlines())<=set(Path('comparison.jsonl').read_text().splitlines())
if __name__=='__main__':main()
