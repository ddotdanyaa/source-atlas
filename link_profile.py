"""Cross-run join on revision, exact path and bytes; only file-level warning flags."""
from pathlib import Path
import collections,json,re
def read(group,stem):
    paths=sorted(Path(group).rglob(stem+'-*.jsonl'))
    assert len(paths)==20
    for p in paths:
        with p.open() as f:yield from map(json.loads,f)
def category(path):
    base=Path(path).name
    if base.startswith('test_') or base.endswith('_test.py'):return 'pattern'
    if set(Path(path).parts)&{'tests','test'}:return 'directory'
    return 'other'
def main():
    warning=collections.defaultdict(set)
    for group in ('signals','selection'):
        for repo,sha,p,digest,_,_,errors,rows,n in read(group,'markers'):
            if not p.endswith('.py'):continue
            warning[repo,sha,p,digest].update(row[2] for row in rows)
    metrics={};samples={};targets=collections.defaultdict(set)
    for r in read('calls','summary'):
        key=r['repo'],r['sha']
        assert key not in metrics
        metrics[key]=collections.Counter(read=r['read'],errors=r['parse_errors'],expected=r['calls'])
    assert len(metrics)==1096
    for repo,sha,p,digest,c,n,target in read('calls','links'):
        key=repo,sha
        m=metrics[key]
        kind=category(p)
        outcome=c[6]
        m['total']+=1
        m[kind]+=1
        m['match'+str(min(n,2))]+=1
        if outcome=='call':continue
        m['assert_candidate']+=1
        labels=warning.get((repo,sha,p,digest),set())
        if n==1:
            m['single']+=1
            if kind=='pattern':
                m['single_pattern']+=1
                targets[key].add((target[0],target[2]))
                if labels:m['warning_file']+=1
                if any(x.startswith('dependency_') for x in labels):m['dependency_file']+=1
        group=(repo,sha,kind,min(n,2),outcome,bool(labels))
        samples.setdefault(group,[repo,sha,p,digest,c,n,target,sorted(labels)])
    with open('counts.jsonl','w') as f:
        for (repo,sha),m in sorted(metrics.items()):
            assert m['total']==m['expected']
            m['distinct_target_locations']=len(targets[repo,sha])
            print(json.dumps([repo,sha,m]),file=f)
    with open('examples.jsonl','w') as f:
        for row in samples.values():print(json.dumps(row),file=f)
if __name__=='__main__':main()
