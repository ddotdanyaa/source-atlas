"""Separate dependency calls, file eligibility and inline candidates."""
import os,subprocess,hashlib,sys,json,base64,re
from pathlib import Path
import atlas,signals
proc=None
executable='./matchfile'
def match(name,data):
    global proc
    if proc is None:
        proc=subprocess.Popen([executable],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    payload=json.dumps(dict(Name=name,Data=base64.b64encode(data).decode())).encode()
    proc.stdin.write(payload+b'\n');proc.stdin.flush()
    return json.loads(proc.stdout.readline())
def extract(path,data):
    go=path.endswith('_test.go')
    py=path.endswith('.py') and b'importorskip' in data
    digest=hashlib.sha256(data).hexdigest()
    if not (go or py):return [path,digest,None,0,0,[],0]
    eligibility=None
    if go:
        name=path.rsplit('/',1)[-1]
        if '\\' in name:return [path,digest,{'name_error':True},0,1,[],0]
        eligibility=match(name,data)
        eligibility['header_lines']=[i for i,l in enumerate(data.split(b'\n'),1) if l.strip().startswith((b'//go:build',b'// +build'))]
    _,_,_,_,err,rows,_=signals.extract(path,data)
    if py:
        parser,q,_=signals.queries['.py']
        root=parser.parse(data).root_node
        for node in signals.b.ts.QueryCursor(q).captures(root).get('node',[]):
            if node.type!='call' or node.has_error:continue
            f=node.child_by_field_name('function')
            if f is None:continue
            tokens=re.sub(rb'\s+',b'',f.text)
            if tokens not in (b'pytest.importorskip',b'importorskip'):continue
            label='direct' if tokens.startswith(b'pytest.') else 'unresolved'
            rows.append([node.start_point.row+1,node.end_point.row+1,'dependency_'+label,None,node.start_byte,node.end_byte])
    return [path,digest,eligibility,1,err,sorted(rows),len(rows)]
def merge():
    files=calls=0
    for p in Path('out').glob('markers-*.jsonl'):
        for row in map(json.loads,p.open()):
            assert len(row[-2])==row[-1]
            files+=1;calls+=row[-1]
    r=json.loads(Path('report.json').read_text())
    assert calls==r['totals']['calls']
    r.update(metric='selection_candidates',output_files=files,limitations='Only *_test.go and Python containing importorskip analyzed. Go MatchFile uses amd64, cgo off, default tool tags. No import resolution, execution, or proof of test discovery. Header line numbers are lexical hints.')
    Path('report.json').write_text(json.dumps(r,indent=2))
if __name__=='__main__':
    atlas.CORPUS='guard_order.txt';atlas.SHARDS=20;atlas.LIMIT_MB=2048
    assert sorted(Path(atlas.CORPUS).read_text().splitlines())==sorted(Path('corpus.txt').read_text().splitlines())
    atlas.SOURCE_BYTES=768000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT={'.py','.go'};atlas.analyze=extract
    atlas.main()
    if sys.argv[1]=='merge':merge()
    else:signals.pack(int(sys.argv[1]))
