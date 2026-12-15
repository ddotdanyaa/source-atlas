"""Audit provenance and literal evidence without inferring runtime success."""
import json,collections
from pathlib import Path
KEY=('repo','rev','path','digest')
def key(r):return tuple(r[k] for k in KEY)
def index(rows):
    by_key={key(r):r for r in rows}
    assert len(by_key)==len(rows)
    return by_key
def reusable(r):return r['state'] in ('ok','non_node')
def classify(r):
    if r['state']=='non_node':return 'out_of_scope'
    if r['state']!='ok':return 'unresolved'
    if r['extra'] or r['missing_name']:return 'literal_difference'
    if not r['literal'] and not r['outputs']:return 'no_names_seen'
    if set(r['outputs'])!=set(r['literal']):return 'partial_literal_evidence'
    return 'same_literal_names'
def annotate(old,new):
    a,b=index(old),index(new)
    assert not a.keys()-b.keys()
    for k,r in b.items():
        prev=a.get(k)
        if prev is None:origin='fresh'
        elif reusable(prev):
            assert prev==r
            origin='reused'
        elif reusable(r):origin='resolved_on_retry'
        else:origin='still_unresolved'
        yield dict(r,origin=origin,prior=prev['state'] if prev else None,prior_http=prev.get('http') if prev else None,comparison=classify(r))
def check():
    x=dict(repo='p/q',rev='abc',path='action.yml',digest='0',state='ok',extra=['b'],outputs=[],literal=['b'],missing_name=[])
    bad=dict(x,state='parse_ValueError')
    assert list(annotate([dict(bad,http=503)],[x]))[0]['prior_http']==503
    assert list(annotate([x],[x]))[0]['comparison']=='literal_difference'
    assert list(annotate([bad],[x]))[0]['origin']=='resolved_on_retry'
    assert list(annotate([bad],[bad]))[0]['origin']=='still_unresolved'
    assert classify(dict(x,extra=[],outputs=['b','c']))=='partial_literal_evidence'
    for k in KEY:
        assert list(annotate([x],[x,dict(x,**{k:'changed'})]))[1]['origin']=='fresh'
    for rows in [[],[x,x],[dict(x,extra=[])]]:
        try:list(annotate([x],rows))
        except AssertionError:pass
        else:raise AssertionError
def report(old,new):
    check()
    rows=list(annotate(old,new))
    stats={field:collections.Counter(r[field] for r in rows) for field in ('origin','comparison')}
    stats['transitions']=collections.Counter((r['prior'] or 'new')+' -> '+r['state'] for r in rows)
    stats['runtime_verified']=False
    return rows,stats
if __name__=='__main__':check()

