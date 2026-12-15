"""Find a keyed literal in Go tests whose field isn't selected by a same-file comparison helper."""
from pathlib import Path
import collections,json,hashlib,sys,re,zipfile
import tree_sitter as ts,tree_sitter_go
import atlas
lang=ts.Language(tree_sitter_go.language())
parser=ts.Parser(lang)
query=ts.Query(lang,'(composite_literal type: (type_identifier) @type) @value (function_declaration) @fn')
def get(n,k):return n.child_by_field_name(k)
def walk(n):
    stack=[n]
    while stack:
        x=stack.pop()
        yield x
        stack.extend(reversed(x.named_children))
def pos(n):return n.start_point.row+1
def extract(path,data):
    r=[path,hashlib.sha256(data).hexdigest(),False,0,0,[],0]
    if not path.endswith('_test.go'):return r
    root=parser.parse(data).root_node
    if root.has_error:
        r[4]=1
        return r
    hits=ts.QueryCursor(query).captures(root)
    fields=collections.defaultdict(dict)
    for lit in hits.get('value',[]):
        typ=get(lit,'type').text
        for e in get(lit,'body').named_children:
            if e.type!='keyed_element':continue
            k=get(e,'key').text
            if re.fullmatch(rb'[A-Za-z_]\w*',k):
                fields[typ].setdefault(k,pos(e))
    for fn in hits.get('fn',[]):
        name=get(fn,'name').text.decode()
        body=get(fn,'body')
        if not body or not re.search('assert|compare|check|verify|equal',name,re.I):continue
        for param in get(fn,'parameters').named_children:
            if param.type!='parameter_declaration':continue
            typ=get(param,'type').text.lstrip(b'*')
            if typ not in fields:continue
            for n in param.children_by_field_name('name'):
                r[3]+=1
                read=set();other=[]
                for x in walk(body):
                    if x.type!='identifier' or x.text!=n.text:continue
                    if x.parent.type=='selector_expression' and get(x.parent,'operand')==x:
                        read.add(get(x.parent,'field').text)
                    else:other.append(pos(x))
                if not read:continue
                for field,line in fields[typ].items():
                    if field not in read:
                        r[5].append([pos(fn),fn.end_point.row+1,name,typ.decode(),n.text.decode(),field.decode(),line,sorted(v.decode() for v in read),other])
    r[6]=len(r[5])
    return r
def checks():
    head=b'package p\ntype C struct{ A,B int };var a=C{B:1};func check(w C){'
    def run(s):return extract('f_test.go',head+s+b'}')[5]
    assert run(b'f(w.A)')[0][5:] == ['B',2,['A'],[]]
    assert not run(b'f(w.A,w.B)') and not run(b'f(1)')
    assert run(b'f(w.A,w)')[0][-1]==[2]
    assert not extract('f.go',head+b'f(w.A)}')[5]
def main(analyze=extract,controls=None):
    checks()
    if controls:controls()
    if sys.argv[1]=='check':return
    targets=list(json.loads(Path('init_targets.json').read_text()))
    assert set(targets)<=set(Path('corpus.txt').read_text().splitlines()) and len(targets)==208
    atlas.CORPUS='field_order.txt';atlas.SHARDS=12;atlas.LIMIT_MB=2048
    Path(atlas.CORPUS).write_text('\n'.join(targets)+'\n')
    atlas.SOURCE_BYTES=900000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT={'.go'};atlas.analyze=analyze
    atlas.main()
    out=Path('out')
    if sys.argv[1]!='merge':
        i=int(sys.argv[1])
        with (out/f'exits-{i}.jsonl').open('w') as f:
            for x,line in zip(map(json.loads,(out/f'summary-{i}.jsonl').read_text().splitlines()),targets[i::12],strict=True):
                assert [x[k] for k in ('host','repo','sha')]==line.split()
                if x['status']!='error':
                    f.write((out/(hashlib.sha256(line.encode()).hexdigest()+'.jsonl')).read_text())
        return
    report=json.loads(Path('report.json').read_text())
    c=collections.Counter()
    with zipfile.ZipFile('exits.zip','w',zipfile.ZIP_DEFLATED) as z:
        for i in range(12):
            f=out/f'exits-{i}.jsonl'
            for p,s,path,sha,_,_,errors,items,count in map(json.loads,f.read_text().splitlines()):
                assert path.endswith('_test.go') and not errors and len(items)==count
                for x in items:
                    if analyze is extract:c['other_use' if x[-1] else 'selectors_only']+=1
                    else:c['empty_literal']+=1
            z.write(f,f.name)
    if analyze is not extract:
        report.update(metric='Go direct calls with empty literals',counts=c,limits='Same file named function and argument position. Guards are direct field != nil only. No type resolution, execution, or quality judgment.')
        Path('report.json').write_text(json.dumps(report,indent=2))
        assert sum(c.values())==report['totals']['calls']
        return
    report.update(metric='Go comparison helper fields',counts=c,limits='208 previously selected Go revisions. Same-file literal only. No call binding, type checking, alias handling, test execution or claims of missing coverage. Counts of read files include non-test Go files.')
    Path('report.json').write_text(json.dumps(report,indent=2))
    assert sum(c.values())==report['totals']['calls']
if __name__=='__main__':main()
