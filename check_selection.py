import selection as s,sys
if len(sys.argv)>1:s.executable=sys.argv[1]
def check():
    py=b'''import pytest
pytest.importorskip("foo")
importorskip("bar")
notes.importorskip("no")
"pytest.importorskip('no')"
# pytest.importorskip("no")
pytest.skip("ok")
'''
    assert [r[:3] for r in s.extract('test_a.py',py)[5]]==[[2,2,'dependency_direct'],[3,3,'dependency_unresolved'],[7,7,'skip']]
    go=b'//go:build !plan9\n\npackage x\nfunc TestX(t *testing.T){ t.Skip("x") }\n'
    _,_,info,_,_,calls,_=s.extract('x_test.go',go)
    assert info['Matches']==dict(linux=True,windows=True,darwin=True,plan9=False)
    assert calls[0][:3]==[4,4,'Skip']
    assert s.match('x_linux_test.go',b'package x')['Matches']==dict(linux=True,windows=False,darwin=False,plan9=False)
    assert s.match('x_test.go',b'//go:build &\n\npackage x')['Errors']
    assert all(s.match('x_test.go',b'package x\nvar v = ' + bytes([96]) + b'\n//go:build linux\n' + bytes([96]))['Matches'].values())
    assert not any(s.match('x_test.go',b'//go:build cgo\n\npackage x')['Matches'].values())
    print('selection controls passed',info['Version'])
if __name__=='__main__':check()
