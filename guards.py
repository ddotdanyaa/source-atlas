"""Compare exact guard and body bytes with identifier-parameterized candidates.
This is a syntactic retrieval index, never a proof of behavioral equivalence.
"""
from pathlib import Path
import collections,hashlib,json,sys,subprocess
import atlas,behavior as b
languages={};queries={}
def h(raw):return hashlib.sha256(raw).hexdigest()
def captures(path,data):
    ext=Path(path).suffix
    if ext not in queries:
        lang=b.ts.Language(b.grammar[ext]())
        languages[ext]=b.ts.Parser(lang)
        kind='if_expression' if ext=='.rs' else 'if_statement'
        queries[ext]=b.ts.Query(lang,'('+kind+') @site')
    root=languages[ext].parse(data).root_node
    return root,b.ts.QueryCursor(queries[ext]).captures(root).get('site',[])
def canonical(n,bindings):
    # Preserve literals, tokens, grouping and call names. Ignore comments.
    out=[];stack=[n]
    while stack:
        x=stack.pop()
        if 'comment' in x.type:continue
        if x.child_count:
            out.append((x.type,x.child_count))
            stack.extend(reversed(x.children))
        elif x.type=='identifier' and x.parent.type not in ('call','call_expression','method_invocation'):
            out.append(('slot',bindings.setdefault(x.text,len(bindings))))
        else:out.append((x.type,x.text))
    return repr(out).encode()
def extract(path,data):
    root,sites=captures(path,data)
    result=[];skips=collections.Counter()
    for x in sorted(sites,key=lambda a:a.start_byte):
        c=x.child_by_field_name('condition');yes=x.child_by_field_name('consequence')
        if x.has_error or not c or not yes:skips['invalid']+=1;continue
        size=x.end_byte-x.start_byte
        if size>4096 or size<80 or c.end_byte-c.start_byte<12:
            skips['size']+=1;continue
        init=x.child_by_field_name('initializer')
        if init:skips['initializer']+=1;continue
        bindings={}
        cond=canonical(c,bindings)
        # Entire statement includes any else / elif and the condition itself.
        full=canonical(x,bindings)
        result.append([x.start_point.row+1,x.end_point.row+int(x.end_point.column>0),
                       x.start_byte,x.end_byte,h(cond),h(full),h(c.text),h(x.text)])
    return [path,h(data),dict(skips),len(sites),int(root.has_error),result,len(result)]
def pack(batch):
    out=Path('out')
    summary=out/f'summary-{batch}.jsonl'
    with (out/f'guards-{batch}.tsv').open('w') as dest:
        for line in summary.read_text().splitlines():
            row=json.loads(line);key=' '.join(row[k] for k in ('host','repo','sha'))
            src=out/(h(key.encode())+'.jsonl')
            if row['status']=='error':
                with (out/f'counts-{batch}.jsonl').open('a') as f:print(json.dumps([key,{'failed_revision':1}]),file=f)
                continue
            cnt=collections.Counter()
            with src.open() as inp:
                for record in inp:
                    repo,sha,path,digest,skips,sites,error,items,count=json.loads(record)
                    assert (repo,sha)==(row['repo'],row['sha'])
                    assert len(items)==count and count+sum(skips.values())==sites
                    cnt.update(skips)
                    for a,z,i,j,c,f,raw,allraw,*extra in items:
                        ref=json.dumps([key,path,digest,a,z,i,j,error],separators=(',',':'))
                        print(Path(path).suffix,c,f,raw,allraw,ref,sep='\t',file=dest)
                        cnt['kept']+=1
            if cnt['kept']!=row['calls'] or sum(cnt.values())!=row['definitions']:raise ValueError(key)
            with (out/f'counts-{batch}.jsonl').open('a') as f:print(json.dumps([key,cnt]),file=f)
def merge():
    import itertools
    from guard_pairs import Witnesses
    totals=collections.Counter()
    expected=set(Path(atlas.CORPUS).read_text().splitlines())
    rows=[json.loads(line) for p in Path('out').glob('counts-*.jsonl') for line in p.read_text().splitlines()]
    if {r[0] for r in rows}!=expected or len(rows)!=len(expected):raise ValueError('incomplete scan')
    for _,cnt in rows:totals.update(cnt)
    paths=sorted(Path('out').glob('guards-*.tsv'))
    assert len(paths)==20
    stream=subprocess.Popen(['sort','-S','1G','--parallel=2',*map(str,paths)],stdout=subprocess.PIPE,env={'LC_ALL':'C','PATH':'/usr/bin:/bin'})
    def parsed():
        for l in stream.stdout:
            ext,cond,full,raw,entire,ref=l.rstrip(b'\n').split(b'\t')
            yield (ext,cond),full,raw,entire,ref
    with open('examples.jsonl','w') as examples,open('groups.jsonl','w') as index,open('additional.jsonl','w') as changes:
        for (ext,cond),items in itertools.groupby(parsed(),key=lambda x:x[0]):
            first=next(items);totals['rows']+=1
            other=next(items,None)
            if other is None:continue
            projects=set();witness={};seen={};count=0;exact=Witnesses()
            for _,full,raw,entire,encoded in itertools.chain([first,other],items):
                ref=json.loads(encoded);repo=ref[0].split()[1].casefold()
                projects.add(repo);count+=1
                item=[ref,full.decode(),raw.decode(),entire.decode()]
                exact.add(repo,item)
                for k,token in [('full',full),('raw',raw),('condition',b'*')]:
                    old=seen.setdefault((k,token),(repo,item))
                    if old[0]==repo:continue
                    a=old[1]
                    if k=='full':label='same_bytes' if a[3]==item[3] else 'same_parameterized'
                    elif k=='raw' and a[1]!=item[1]:label='same_guard_different_structure'
                    elif k=='condition' and a[1]!=item[1] and a[2]!=item[2]:label='similar_guard_different_structure'
                    else:continue
                    witness.setdefault(label,[a,item])
            totals['rows']+=count-1
            if len(projects)<2:continue
            totals['multi_repo_groups']+=1
            print(json.dumps([ext.decode(),cond.decode(),count,len(projects)]),file=index)
            assert witness.keys()<=exact.pairs.keys()
            for label,pair in exact.pairs.items():
                if label not in witness:
                    totals['additional_'+label]+=1
                    print(json.dumps([label,cond.decode(),pair]),file=changes)
                else:pair=witness[label]
                totals[label]+=1
                print(json.dumps([label,cond.decode(),pair]),file=examples)
    if stream.wait() or totals['rows']!=totals['kept']:raise ValueError(totals)
    report=json.loads(Path('report.json').read_text())
    report.update(metric='if_statements_and_filtered_candidates',groups=totals,
                  limitations='One witness per class per extension and parameterized condition. Only filtered rows. Bindings are syntactic. Semantic equality is not established.')
    Path('report.json').write_text(json.dumps(report,indent=2))
    print(totals)
if __name__=='__main__':
    atlas.CORPUS='guard_order.txt';atlas.SHARDS=20;atlas.LIMIT_MB=2048
    if sorted(Path(atlas.CORPUS).read_text().splitlines())!=sorted(Path('corpus.txt').read_text().splitlines()):raise ValueError('changed corpus')
    atlas.SOURCE_BYTES=768000000;atlas.SOURCE_SECONDS=1200;atlas.DOWNLOAD_TIMEOUT=240
    atlas.EXT=set(b.grammar);atlas.analyze=extract
    atlas.main()
    if sys.argv[1]=='merge':merge()
    else:pack(int(sys.argv[1]))
