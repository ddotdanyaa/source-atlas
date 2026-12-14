"""Syntactic sites only. Clauses are not independent outcomes or runtime evidence."""
import behavior as b,atlas,hashlib,sys,json,collections
from pathlib import Path
sites={'switch_statement','switch_expression','expression_switch_statement','type_switch_statement','match_expression','match_statement','try_statement','try_with_resources_statement'}
arms={'expression_case','default_case','type_case','switch_case','switch_default','match_arm','case_clause','switch_block_statement_group','switch_rule','catch_clause','except_clause','else_clause','finally_clause'}
exits={'throw_statement','raise_statement','return_statement','continue_statement','break_statement','fallthrough_statement','yield_statement','return_expression','break_expression','continue_expression'}
def shape(node):
    # All markers below this clause, not necessarily reached. Stop at nested sites.
    stack=[node];markers=set()
    while stack:
        item=stack.pop()
        if item.type in b.functions or item.type in sites:continue
        if item.type in exits:markers.add(item.type)
        stack.extend(item.named_children)
    return sorted(markers)
def last_line(x):
    return max(x.start_point.row+1,x.end_point.row+int(x.end_point.column>0))
def extract(path,data):
    ext=Path(path).suffix
    if ext not in b.parsers:b.parsers[ext]=b.ts.Parser(b.ts.Language(b.grammar[ext]()))
    root=b.parsers[ext].parse(data).root_node
    rows=[];stack=[root];defs=0
    while stack:
        x=stack.pop()
        stack.extend(x.named_children)
        defs+=int(x.type in b.functions)
        if x.type not in sites:continue
        body=x.child_by_field_name('body')
        parts=[]
        if x.type.startswith('try'):
            if body is not None:parts.append(('body',body))
            container=x
        else:container=body or x
        parts.extend((a.type,a) for a in container.named_children if a.type in arms)
        rows.append([x.type,x.start_point.row+1,last_line(x),
                     [[kind,a.start_point.row+1,last_line(a),shape(a)] for kind,a in parts],
                     bool(x.has_error),x.start_byte,x.end_byte])
    return [path,hashlib.sha256(data).hexdigest(),bool(rows),defs,int(root.has_error),rows,len(rows)]
def merge():
    totals=collections.Counter()
    records=[]
    summaries=[json.loads(l) for f in Path('out').glob('summary-*.jsonl') for l in f.read_text().splitlines()]
    for m in summaries:
        key=' '.join(m[k] for k in ('host','repo','sha'))
        path=Path('out')/(hashlib.sha256(key.encode()).hexdigest()+'.jsonl')
        c=collections.Counter();samples={};files=set()
        if path.exists():
            with path.open() as f:
                for line in f:
                    repo,sha,name,digest,_,_,error,rows,count=json.loads(line)
                    if (repo,sha)!=(m['repo'],m['sha']) or count!=len(rows) or name in files:raise ValueError(key)
                    files.add(name)
                    for row in rows:
                        kind,a,z,parts,broken,*_=row
                        state='error' if broken else 'empty' if not parts else 'located'
                        c[kind+'/'+state]+=1
                        k=(kind,state)
                        rank=(error,any(t in name.lower() for t in ('test','fixture','vendor','example')),z-a,name,a)
                        if k not in samples or rank<samples[k][0]:samples[k]=(rank,[name,digest,row])
        if sum(c.values())!=m['calls'] or sum(m.get('skip_reasons',{}).values())!=m['skipped']:raise ValueError(key)
        totals.update(c)
        records.append(dict(key=key,counts=c,samples=[v[1] for v in samples.values()]))
    with open('sites.jsonl','w') as f:
        for record in sorted(records,key=lambda r:r['key']):print(json.dumps(record),file=f)
    p=Path('report.json')
    report=json.loads(p.read_text())
    report.update(metric='syntactic_sites',site_counts=totals)
    p.write_text(json.dumps(report,indent=2))
if __name__=='__main__':
    atlas.CORPUS='corpus.txt';atlas.SHARDS=20;atlas.LIMIT_MB=2048
    if sys.argv[2:]==['retry']:
        atlas.CORPUS='controls_retry.txt'
        keys=Path(atlas.CORPUS).read_text().splitlines()
        if len(keys)!=atlas.SHARDS or not set(keys)<=set(Path('corpus.txt').read_text().splitlines()):
            raise ValueError('invalid subset')
        atlas.SOURCE_BYTES=768000000
        atlas.SOURCE_SECONDS=480
    atlas.EXT=set(b.grammar);atlas.analyze=extract
    atlas.main()
    if sys.argv[1]=='merge':merge()

