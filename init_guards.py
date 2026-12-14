"""Go initializer subset. Keep short conditions and preserve initializer provenance."""
import json,sys,collections
from pathlib import Path
import guards,atlas
def extract(path,data):
    root,sites=guards.captures(path,data)
    result=[];skips=collections.Counter()
    for x in sorted(sites,key=lambda a:a.start_byte):
        c=x.child_by_field_name('condition');yes=x.child_by_field_name('consequence')
        if x.has_error or not c or not yes:skips['invalid']+=1;continue
        init=x.child_by_field_name('initializer')
        if not init:skips['no_initializer']+=1;continue
        if x.end_byte-x.start_byte>4096:skips['oversize']+=1;continue
        bindings={}
        prefix=guards.canonical(init,bindings)
        header=prefix+b'\x00'+guards.canonical(c,bindings)
        whole=guards.canonical(x,bindings)
        result.append([x.start_point.row+1,x.end_point.row+int(x.end_point.column>0),
                       x.start_byte,x.end_byte,guards.h(header),guards.h(whole),
                       guards.h(data[init.start_byte:c.end_byte]),guards.h(x.text),
                       int(x.end_byte-x.start_byte>=80 and c.end_byte-c.start_byte>=12)])
    return [path,guards.h(data),dict(skips),len(sites),int(root.has_error),result,len(result)]
def audit(batch,targets):
    out=Path('out')
    with (out/f'init-{batch}.jsonl').open('w') as f:
        for line in (out/f'summary-{batch}.jsonl').read_text().splitlines():
            row=json.loads(line)
            key=' '.join(row[k] for k in ('host','repo','sha'))
            recovered=short=0
            if row['status']!='error':
                with (out/(guards.h(key.encode())+'.jsonl')).open() as inp:
                    for l in inp:
                        for item in json.loads(l)[7]:
                            if item[-1]:recovered+=1
                            else:short+=1
            print(json.dumps([key,targets[key],recovered,short,row['status']]),file=f)
def main():
    targets=json.loads(Path('init_targets.json').read_text())
    if not set(targets)<=set(Path('corpus.txt').read_text().splitlines()) or len(targets)!=208 or sum(targets.values())!=147374:raise ValueError('bad cohort')
    atlas.CORPUS='init_order.txt';atlas.SHARDS=20;atlas.LIMIT_MB=2048
    Path(atlas.CORPUS).write_text('\n'.join(targets)+'\n')
    atlas.SOURCE_BYTES=768000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT={'.go'};atlas.analyze=extract
    atlas.main()
    if sys.argv[1]!='merge':
        audit(int(sys.argv[1]),targets)
        guards.pack(int(sys.argv[1]));return
    guards.merge()
    rows=[json.loads(l) for f in Path('out').glob('init-*.jsonl') for l in f.read_text().splitlines()]
    assert len(rows)==len(targets) and {r[0] for r in rows}==set(targets)
    report=json.loads(Path('report.json').read_text())
    report.update(metric='Go if with initializer including short headers',recovered=sum(r[2] for r in rows),shorter=sum(r[3] for r in rows),mismatch=[r for r in rows if r[1]!=r[2] or r[4]=='error'])
    assert report['recovered']+report['shorter']==report['groups']['kept']
    Path('report.json').write_text(json.dumps(report,indent=2))
    if report['mismatch']:raise ValueError('inspect unmatched versions')
if __name__=='__main__':main()
