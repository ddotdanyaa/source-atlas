"""Static packaging declarations. Never evaluate workflow expressions or run code."""
import atlas,sys,hashlib,yaml,json,zipfile,collections
from pathlib import Path
from yaml.nodes import ScalarNode,MappingNode,SequenceNode
def mapping(n):
    if not isinstance(n,MappingNode):raise ValueError()
    r={}
    for k,v in n.value:
        if not isinstance(k,ScalarNode) or k.value in r or k.value=='<<':raise ValueError()
        r[k.value]=v
    return r
def text(n):
    if n is None:return ''
    if not isinstance(n,ScalarNode):raise ValueError()
    return n.value.strip()
def policy(path,data):
    r=[path,hashlib.sha256(data).hexdigest(),False,0,0,[],0]
    if Path(path).parent.as_posix()!='.github/workflows':return r
    r[2]=True
    try:
        # Only compose, do not construct objects. Reject aliases, anchors and merges.
        if any(isinstance(t,(yaml.tokens.AliasToken,yaml.tokens.AnchorToken)) for t in yaml.scan(data)):
            raise ValueError()
        jobs=mapping(mapping(yaml.compose(data,Loader=yaml.BaseLoader))['jobs'])
        r[3]=len(jobs)
        for job in jobs.values():
            j=mapping(job)
            if 'steps' not in j:continue
            if not isinstance(j['steps'],SequenceNode):raise ValueError()
            earlier=[]
            for step in j['steps'].value:
                m=mapping(step)
                action=text(m.get('uses')).lower()
                if action.startswith('actions/upload-artifact@'):
                    opts=mapping(m['with']) if 'with' in m else {}
                    policy=text(opts.get('if-no-files-found')).lower() or 'default'
                    if policy not in ('default','error','warn','ignore'):policy='other'
                    version=action.split('@',1)[1]
                    if version not in ('v2','v3','v4','v5','v6','v7'):version='other'
                    locations=[p for p in text(opts.get('path')).splitlines() if p.strip() and not p.strip().startswith('!')]
                    r[5].append([m['uses'].start_mark.line+1,version,policy,len(locations),
                                 text(m.get('continue-on-error')).lower()=='true',
                                 text(j.get('continue-on-error')).lower()=='true',
                                 earlier.copy(),bool(m.get('if'))])
                if text(m.get('continue-on-error')).lower()=='true':
                    earlier.append(m['continue-on-error'].start_mark.line+1)
        r[6]=len(r[5])
    except (ValueError,TypeError,yaml.YAMLError,KeyError,RecursionError,UnicodeError,OverflowError):
        r[4:]=[1,[],0]
    return r
def main():
    atlas.EXT={'.yml','.yaml'}
    atlas.CORPUS='guard_order.txt'
    atlas.SHARDS=12
    atlas.LIMIT_MB=2048
    atlas.DOWNLOAD_TIMEOUT=240
    atlas.analyze=policy
    lines=Path(atlas.CORPUS).read_text().splitlines()
    assert sorted(lines)==sorted(Path('corpus.txt').read_text().splitlines())
    atlas.main()
    out=Path('out')
    if sys.argv[1]!='merge':
        i=int(sys.argv[1])
        with (out/f'policies-{i}.jsonl').open('wb') as dest:
            for meta,pin in zip(map(json.loads,(out/f'summary-{i}.jsonl').read_text().splitlines()),lines[i::12],strict=True):
                assert pin==' '.join(meta[k] for k in ('host','repo','sha'))
                if meta['status']=='error':continue
                dest.write((out/(hashlib.sha256(pin.encode()).hexdigest()+'.jsonl')).read_bytes())
        return
    rows=[]
    for i in range(12):
        pins={tuple(p.split()[1:]) for p in lines[i::12]}
        for r in map(json.loads,(out/f'policies-{i}.jsonl').read_text().splitlines()):
            assert tuple(r[:2]) in pins and len(r[7])==r[8]
            rows.append(r)
    rep=json.loads(Path('report.json').read_text())
    rep.update(metric='workflow_artifact_declarations',workflows=len(rows),unparsed=sum(r[6] for r in rows),
               limits='Read includes non-workflow YAML. Only direct declarations, no expression evaluation, no job execution or proof of required file set.')
    Path('report.json').write_text(json.dumps(rep,indent=2))
    with zipfile.ZipFile('policies.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('records.jsonl',''.join(json.dumps(r)+'\n' for r in rows))
if __name__=='__main__':main()
