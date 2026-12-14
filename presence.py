"""JS/TS: find optional-value guards feeding writes. A hint, not a bug report."""
from pathlib import Path
import re,sys,json,collections
import atlas,guards
names=r'[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*){0,5}'
condition=re.compile(r'(?P<key>'+names+r')\s*(?:(?P<op>!==|!=)\s*(?P<absence>null|undefined))?$')
def classify(c):
    if c.type=='parenthesized_expression' and len(c.named_children)==1:c=c.named_children[0]
    raw=c.text.decode('utf-8','replace')
    terms=re.split(r'\s*&&\s*',raw)
    if len(terms)>2:return
    m=condition.fullmatch(terms[-1])
    if not m:return
    key=m['key']
    if len(terms)==2 and not (re.fullmatch(names,terms[0]) and key.startswith(terms[0]+'.')):return
    label='truth' if not m['op'] else 'nullish' if m['op']=='!=' else 'except_'+m['absence']
    return key,label
def extract(path,data):
    root,sites=guards.captures(path,data)
    result=[]
    for x in sites:
        c=x.child_by_field_name('condition');yes=x.child_by_field_name('consequence')
        if x.has_error or not c or not yes or x.end_byte-x.start_byte>1200:continue
        choice=classify(c)
        if not choice:continue
        key,label=choice
        writes=[]
        for n in guards.b.children(yes) if yes.type=='statement_block' else [yes,*guards.b.children(yes)]:
            if n.type=='call_expression':
                f=n.child_by_field_name('function')
                if not f or f.type!='member_expression':continue
                prop=f.child_by_field_name('property')
                if not prop or prop.text not in (b'push',b'set',b'append',b'add',b'setItem'):continue
                dest=n.child_by_field_name('arguments')
                action=prop.text.decode()
            elif n.type=='assignment_expression':
                dest=n.child_by_field_name('right')
                action='assign'
            else:continue
            if not dest:continue
            direct=False;parent=False
            for v in [dest,*guards.b.children(dest)]:
                if v.type not in ('identifier','member_expression','shorthand_property_identifier'):continue
                if v.text==key.encode():direct=True
                if '.' in key and v.text==key.rsplit('.',1)[0].encode():parent=True
            if direct or parent:writes.append([n.start_point.row+1,action,'key' if direct else 'parent'])
        if writes:result.append([x.start_point.row+1,x.end_point.row+int(x.end_point.column>0),label,bool(x.child_by_field_name('alternative')),writes,guards.h(x.text)])
    return [path,guards.h(data),[],len(sites),int(root.has_error),sorted(result),len(result)]
def merge():
    r=json.loads(Path('report.json').read_text())
    counts=collections.Counter();projects=collections.defaultdict(set)
    anchor=[]
    with open('presence_counts.jsonl','w') as dest:
        for path in sorted(Path('out').glob('markers-*.jsonl')):
            for repo,sha,p,digest,_,_,errors,rows,n in map(json.loads,path.open()):
                assert len(rows)==n
                for a,b,label,alt,writes,h in rows:
                    counts[label]+=1;projects[label].add((repo,sha))
                    if repo=='jenkinsci/blueocean-plugin' and p.endswith('/PipelineSyntaxConverter.js') and a==253:anchor.append([a,label,writes])
                print(json.dumps([repo,sha,p,dict(collections.Counter(x[2] for x in rows)),errors]),file=dest)
    assert sum(counts.values())==r['totals']['calls']
    r.update(metric='guarded_write_candidates',conditions=counts,revisions={k:len(v) for k,v in projects.items()},anchor=anchor,limitations='Lexical guard and identifier use, including subexpressions and immediate parent access. No value flow, type or reachability guarantee.')
    Path('report.json').write_text(json.dumps(r,indent=2))
    assert anchor and r['status'].get('error',0)==0
if __name__=='__main__':
    atlas.CORPUS='guard_order.txt';atlas.SHARDS=12;atlas.LIMIT_MB=2048
    assert sorted(Path(atlas.CORPUS).read_text().splitlines())==sorted(Path('corpus.txt').read_text().splitlines())
    atlas.SOURCE_BYTES=768000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT={'.js','.jsx','.ts','.tsx','.mjs'};atlas.analyze=extract
    atlas.main()
    if sys.argv[1]=='merge':merge()
    else:
        i=int(sys.argv[1])
        with open(f'out/markers-{i}.jsonl','w') as dest:
            for line in Path(atlas.CORPUS).read_text().splitlines()[i::atlas.SHARDS]:
                p=Path('out')/(guards.h(line.encode())+'.jsonl')
                if p.exists():
                    for row in p.open():dest.write(row)
