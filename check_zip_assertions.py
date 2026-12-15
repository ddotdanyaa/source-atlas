from zip_assertions import extract
def rows(s):return extract('test.py',s.encode())[5]
sample="""async def test_records():
    for row, output in zip(rows, results):
        assert row == output
"""
assert rows(sample)==[[1,2,3,3,3,['Name','Name'],[],0]]
assert rows(sample.replace('results)', 'results,strict=True)'))[0][6]==['strict']
assert rows(sample.replace('results)', 'results,strict=False)'))[0][6]==[]
assert rows(sample+'    assert len(rows)==len(results)')[0][6]==['length']
assert rows(sample.replace('zip(rows, results)','enumerate(zip(rows, results))'))
assert not rows(sample.replace('test_records','records'))
assert not rows(sample.replace('assert row','return row'))
assert all(x==y for x,y in zip([1,2],[]))
try:list(zip([1,2],[],strict=True))
except ValueError:pass
else:raise AssertionError
