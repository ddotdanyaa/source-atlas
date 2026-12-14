"""Cross-index public regression artifacts.

Duplicate groups use SHA-256 from the available file rows in the selected
first/retry artifacts. Atlas omits files without signals or recorded calls,
and archive limits or failures can leave further files unavailable.
Equal hashes indicate identical bytes. Lead pairs are lexical candidates.
"""
import collections as C, json, itertools, pathlib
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
 pairs=C.defaultdict(dict); counts=C.Counter()
 occurrences=C.defaultdict(set)
 file_rows=0
 for folder in ('first','retry'):
  for rowdata in rows(folder,'*.jsonl'):
   if isinstance(rowdata,dict):continue
   repo,sha,path,digest,tags,_,errors,_,_=rowdata
   k=repo,sha
   if k not in merged:raise ValueError(k)
   selected_folder='retry' if k in retry else 'first'
   if folder!=selected_folder:continue
   file_rows+=1
   occurrences[digest].add((repo,sha,path))
   if len(tags)<2:continue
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
 duplicate_groups=[
  dict(sha256=digest,occurrences=sorted(locations))
  for digest,locations in sorted(occurrences.items()) if len(locations)>1
 ]
 duplicate_report=dict(
  scope='available_file_rows_after_retry_selection',
  file_rows=file_rows,
  groups=duplicate_groups,
 )
 (out/'duplicates.json').write_text(json.dumps(duplicate_report))
 overlaps=[
  group['occurrences'] for group in duplicate_groups
  if len({repo for repo,sha,path in group['occurrences']})>1
 ]
 (out/'identical.json').write_text(json.dumps(overlaps))
 status=[dict(repo=k[0],sha=k[1],status=x['status'],read=x['read'],pairs=sum(k in v for v in pairs.values())) for k,x in sorted(merged.items())]
 (out/'coverage.json').write_text(json.dumps(status))
 report={'revisions':len(merged),'pair_types':len(pairs),'leads':sum(map(len,pairs.values())),'distinct_repos_with_leads':len({r['repo'] for r in status if r['pairs']}),'shared_files':len(overlaps),'pairs':{'/'.join(k):len(v) for k,v in sorted(pairs.items())}}
 (out/'stats.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':run()
