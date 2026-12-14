"""Static candidates for selective test execution. Does not run upstream code."""
from pathlib import Path
import collections,hashlib,json,re,sys
import atlas,behavior as b
patterns={
 '.py':rb'(?:pytest\.mark\.|pytest\.|unittest\.|self\.)?(skipIf|skipUnless|skipTest|skipif|skip|xfail|expectedFailure)',
 '.java':rb'@(Disabled|Ignore|EnabledIf|DisabledIf|DisabledOnOs|EnabledOnOs|Requires)',
 '.go':rb'\w+\.(Skip|Skipf|SkipNow)',
 '.rs':rb'#\[(ignore|should_panic)',
 '.js':rb'(?:it|test|describe)(?:\.(?:concurrent|serial))?\.(only|skip|todo|fixme|fails)|(?:^)(xit|xdescribe|fit|fdescribe)'}
allowed={'.py':{'decorator','call'},'.java':{'annotation','marker_annotation'},'.go':{'call_expression'},'.rs':{'attribute_item'},'.js':{'call_expression'}}
queries={}
def extract(path,data):
    ext=Path(path).suffix
    kind=ext if ext in patterns else '.js'
    if ext not in queries:
        language=b.ts.Language(b.grammar[ext]())
        q=' '.join('('+k+') @node' for k in sorted(allowed[kind]))
        queries[ext]=b.ts.Parser(language),b.ts.Query(language,q),re.compile(patterns[kind]+rb'(?!\w)')
    parser,q,rx=queries[ext]
    likely=int(bool(re.search(r'(^|[/_.-])(__tests__|tests?|specs?)([/_.-]|$)|Test[s]?\.',path,re.I)))
    root=parser.parse(data).root_node
    rows=[]
    for node in b.ts.QueryCursor(q).captures(root).get('node',[]):
        if node.has_error:continue
        if kind=='.py' and node.type=='call' and node.parent.type=='decorator':continue
        raw=data[node.start_byte:node.start_byte+128]
        if node.type=='decorator':raw=raw[1:].lstrip()
        match=rx.match(raw)
        if not match:continue
        if node.type in ('call','call_expression'):
            callee=node.child_by_field_name('function')
            if not callee or callee.end_byte-node.start_byte!=match.end():continue
        label=next(x for x in match.groups() if x).decode()
        rows.append([node.start_point.row+1,node.end_point.row+int(node.end_point.column>0),label,likely,node.start_byte,node.end_byte])
    return [path,hashlib.sha256(data).hexdigest(),[],0,int(root.has_error),sorted(rows),len(rows)]
def pack(i):
    out=Path('out')
    with (out/f'markers-{i}.jsonl').open('w') as f:
        for line in Path('guard_order.txt').read_text().splitlines()[i::20]:
            path=out/(hashlib.sha256(line.encode()).hexdigest()+'.jsonl')
            if path.exists():
                for x in path.open():f.write(x)
def merge():
    counts=collections.Counter()
    paths=set()
    for path in Path('out').glob('markers-*.jsonl'):
        for line in path.open():
            repo,sha,p,digest,_,_,errors,rows,n=json.loads(line)
            assert n==len(rows) and (repo,sha,p) not in paths
            paths.add((repo,sha,p))
            for a,c,label,likely,*_ in rows:counts[(Path(p).suffix,label,likely,errors)]+=1
    r=json.loads(Path('report.json').read_text())
    assert sum(counts.values())==r['totals']['calls']
    r.update(metric='static_test_marker_candidates',counts=[[*k,v] for k,v in sorted(counts.items())],limitations='Markers may be unrelated calls or inactive. No assertion about test discovery, execution or results.')
    Path('report.json').write_text(json.dumps(r,indent=2))
if __name__=='__main__':
    atlas.CORPUS='guard_order.txt';atlas.SHARDS=20;atlas.LIMIT_MB=2048
    assert sorted(Path(atlas.CORPUS).read_text().splitlines())==sorted(Path('corpus.txt').read_text().splitlines())
    atlas.SOURCE_BYTES=768000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT=set(b.grammar);atlas.analyze=extract
    atlas.main()
    if sys.argv[1]=='merge':merge()
    else:pack(int(sys.argv[1]))
