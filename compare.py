"""Cross-index public regression artifacts. Neighbors are leads, not proof."""
import collections as C, json, itertools, pathlib, sys
P=pathlib.Path
def rows(folder,pattern):
 for f in sorted(P(folder).rglob(pattern)):
  with f.open() as stream:
   for line in stream:yield json.loads(line)
def key(x):return x['repo'],x['sha']
def run():
 previous={key(x):x for x in rows('first','summary-*.jsonl')}
 retry={key(x):x for x in rows('retry','summary-*.jsonl')}
 expected={(r,s) for h,r,s in (x.split() for x in P('corpus.txt').read_text().splitlines())}
 if set(previous)!=expected or set(retry)!={k for k,x in previous.items() if not x['read']}:raise ValueError('input coverage')
 merged=previous|retry
 pairs=C.defaultdict(dict); counts=C.Counter(); seen=C.defaultdict(set); common=C.defaultdict(list)
 for folder in ('first','retry'):
  for rowdata in rows(folder,'*.jsonl'):
   if isinstance(rowdata,dict):continue
   repo,sha,path,digest,tags,defs,errors,calls,count=rowdata
   k=repo,sha
   if folder=='first' and k in retry:continue
   if k not in merged:raise ValueError(k)
   if len(tags)<2:continue
   seen[k].update(tags)
   if len(tags)>=3 and count and len(common[digest])<10:common[digest].append([repo,sha,path])
   for a,b in itertools.combinations(sorted(tags),2):
    dist=abs(tags[a]-tags[b])
    if dist>30:continue
    index=(a,b)
    rank=(int(errors>0),int('test' in path.lower()),dist,path)
    counts[k,index]+=1
    if k not in pairs[index] or rank<pairs[index][k][0]:
     pairs[index][k]=(rank,[repo,sha,path,tags[a],tags[b],digest])
 out=P('analysis');out.mkdir(exist_ok=True)
 with (out/'leads.jsonl').open('w') as f:
  for pair,group in sorted(pairs.items()):
   for k,(rank,row) in sorted(group.items()):print(json.dumps([*pair,*row,counts[k,pair]]),file=f)
 overlaps=[v for v in common.values() if len(set(r[0] for r in v))>1]
 (out/'identical.json').write_text(json.dumps(overlaps))
 status=[dict(repo=k[0],sha=k[1],status=x['status'],read=x['read'],pairs=sum(k in v for v in pairs.values())) for k,x in sorted(merged.items())]
 (out/'coverage.json').write_text(json.dumps(status))
 report={'revisions':len(merged),'pair_types':len(pairs),'leads':sum(map(len,pairs.values())),'distinct_repos_with_leads':len({r['repo'] for r in status if r['pairs']}),'shared_files':len(overlaps),'pairs':{'/'.join(k):len(v) for k,v in sorted(pairs.items())}}
 (out/'stats.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':run()
