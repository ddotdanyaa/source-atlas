"""Index structural alternatives. No execution or interpretation of upstream code."""
import re, json, collections, sys
from pathlib import Path
import tree_sitter as ts
import tree_sitter_python as py, tree_sitter_rust as rs, tree_sitter_typescript as tt
import tree_sitter_javascript as js, tree_sitter_go as go, tree_sitter_java as java
import atlas
grammar={'.py':py.language,'.rs':rs.language,'.ts':tt.language_typescript,'.tsx':tt.language_tsx,'.js':js.language,'.jsx':js.language,'.mjs':js.language,'.go':go.language,'.java':java.language}
parsers={}
functions=set('function_definition function_item function_declaration method_definition method_declaration arrow_function function_expression'.split())
calls=set('call call_expression method_invocation'.split())
forks=set('if_statement if_expression'.split())
def children(n):
    stack=list(n.named_children)
    while stack:
        x=stack.pop()
        if x.type in functions:continue
        yield x
        stack.extend(x.named_children)
def name(n):
    if n is None:return ''
    return n.text[:400].decode('utf8','replace')[:100]
def effect(n):
    if not n:return 'implicit'
    if n.type in ('raise_statement','throw_statement'):return 'throw'
    if n.type=='return_statement':
        if not n.named_children:return 'return:empty'
        v=n.named_children[-1]
        return 'return:'+(name(v) if name(v) in ('true','false','True','False','None','null','0','1') else v.type)
    return ''
def extract(path,data,*,include_unclassified=False):
    ext=Path(path).suffix
    if ext not in parsers:parsers[ext]=ts.Parser(ts.Language(grammar[ext]()))
    t=parsers[ext].parse(data)
    stack=[t.root_node];count=0;rows=[]
    while stack:
        f=stack.pop()
        if f.type in functions:
            count+=1
            label=name(f.child_by_field_name('name') or f.parent.child_by_field_name('name'))
            body=f.child_by_field_name('body')
            if not body or not label:continue
            stack.extend(x for x in body.named_children if x.type in functions)
            if f.has_error:continue
            for b in children(body):
                if b.type not in forks:continue
                yes=b.child_by_field_name('consequence')
                no=b.child_by_field_name('alternative')
                if not yes:continue
                def describe(n):
                    if not n:return []
                    out=[]
                    for x in [n,*children(n)]:
                        v=effect(x)
                        if x.type in ('assignment','assignment_expression'):
                            target=x.child_by_field_name('left')
                            if target and target.type in ('attribute','member_expression'):
                                v='write:'+name(target).split('.')[-1]
                        if x.type in calls:
                            target=x.child_by_field_name('function') or x.child_by_field_name('name')
                            if target and target.type in ('identifier','field_identifier','attribute','member_expression','selector_expression','field_expression'):
                                v='call:'+name(target).split('.')[-1]
                        if v:out.append([x.start_point.row+1,v])
                    return sorted(out)
                a,c=describe(yes),describe(no)
                end=b.end_point.row+1
                if no is None and (b.parent==body or b.parent.type in ('block','statement_block','statement_list')):
                    # Only direct terminating guards and straight-line successors.
                    final=yes
                    if yes.type in ('block','statement_block') and yes.named_children:
                        final=yes.named_children[-1]
                    if final.type not in ('return_statement','throw_statement','raise_statement'):continue
                    nxt=b.next_named_sibling
                    while nxt:
                        if nxt.type not in ('comment','expression_statement','return_statement','throw_statement','raise_statement','lexical_declaration','local_variable_declaration','assignment_statement','short_var_declaration'):break
                        c.extend(describe(nxt))
                        end=nxt.end_point.row+1
                        if effect(nxt):break
                        nxt=nxt.next_named_sibling
                if not a or not c or {v for _,v in a}=={v for _,v in c}:continue
                names=' '.join([label]+[v for _,v in a+c])
                split=re.sub(r'(?<=[a-z])(?=[A-Z])',' ',names.replace('_',' '))
                tags=sorted({m.lastgroup for m in atlas.RX.finditer(names+' '+split)})
                if tags or include_unclassified:rows.append([label,b.start_point.row+1,end,tags,a,c])
        else:stack.extend(f.named_children)
    return [path,atlas.hashlib.sha256(data).hexdigest(),bool(rows),count,int(t.root_node.has_error),rows,len(rows)]
def pairs(group):
    # One reproducible witness per name and shared topic. No semantic verdict.
    topics=collections.defaultdict(list)
    for row in sorted(group):
        for tag in row[6]:topics[tag].append(row)
    emitted=set()
    def signature(row):
        return tuple(frozenset(v for _,v in half) for half in row[7:9])
    for tag in sorted(topics):
        items=topics[tag]
        if len({x[0] for x in items})<2 or len({signature(x) for x in items})<2:continue
        for i,x in enumerate(items):
            sig=signature(x)
            other=next((y for y in items[i+1:] if x[0]!=y[0] and x[-1]!=y[-1] and sig!=signature(y)),None)
            if other:
                key=json.dumps([x,other])
                if key not in emitted:
                    emitted.add(key)
                    yield [x,other]
                break

def summarize():
    by=collections.defaultdict(list);counts=collections.Counter(); witnesses={};revs=set()
    for p in Path('out').glob('*.jsonl'):
        if p.name.startswith('summary-'):continue
        for line in p.open():
            repo,sha,path,digest,_,_,error,rows,_=json.loads(line)
            for label,start,end,tags,a,b in rows:
                revs.add((repo,sha))
                sample=[repo,sha,path,label,start,end,tags,a,b,digest]
                for tag in tags:
                    counts[tag]+=1
                    k=(repo,sha,tag)
                    rank=(bool(re.search(r'test|fixtures|demo|examples|vendor',path,re.I)),error,end-start,path,start)
                    if k not in witnesses or (rank,sample)<witnesses[k]:witnesses[k]=(rank,sample)
                by[label].append(sample)
    with open('examples.jsonl','w') as f:
        for _,row in sorted(witnesses.values()):print(json.dumps(row),file=f)
    conflicts=0
    with open('differences.jsonl','w') as f:
        for label in sorted(by):
            for pair in pairs(by[label]):
                print(json.dumps(pair),file=f);conflicts+=1
    print(len(revs),counts,conflicts)
    if not revs or not conflicts:raise ValueError('no comparisons')
if __name__=='__main__':
    atlas.CORPUS='corpus.txt';atlas.SHARDS=20
    atlas.LIMIT_MB=2048
    atlas.EXT=set(grammar)
    atlas.analyze=extract
    atlas.main()
    if sys.argv[1]=='merge':summarize()
