from receipt_policy import policy,Path
p='.github/workflows/receipt-control.yml'
b=Path(p).read_bytes()
r=policy(p,b)
assert r[4]==0 and r[6]==4
assert [(v[2],v[3],v[4],len(v[6])) for v in r[5]]==[('default',1,False,0),('error',1,True,0),('error',2,False,1),('error',1,False,1)]
assert all(b'actions/upload-artifact@v4' in b.splitlines()[v[0]-1] for v in r[5])
assert not policy('example/'+p,b)[2]
for bad in [b'jobs: [',b'jobs: {}\njobs: {}',b'jobs: &a {}',b'jobs: {test: {steps: 3}}']:
    assert policy(p,bad)[4]==1
assert policy(p,b'jobs: {example: {uses: reusable}}')[4:]==[0,[],0]

import yaml
assert 'workflow_dispatch' in yaml.load(Path('.github/workflows/policies.yml').read_bytes(),Loader=yaml.BaseLoader)['on']
