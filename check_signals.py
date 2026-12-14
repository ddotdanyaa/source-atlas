from signals import extract
cases=[
 ('test_a.py',b'@pytest.mark.skipif(True,reason="a")\ndef test_a():\n self.skipTest("x")\n # pytest.skip()\n s="pytest.skip()"\n', ['skipif','skipTest']),
 ('a.spec.ts',b'test.only("x",()=>{});test.skip("y",()=>{});test.skipMore();', ['only','skip']),
 ('a_test.go',b'package a\nfunc TestA(t *testing.T){ t.Skip("x") }',['Skip']),
 ('a.rs',b'#[ignore]\n#[should_panic]\nfn f(){}',['ignore','should_panic']),
 ('ATest.java',b'class A{@Disabled void testA(){}}',['Disabled']),
 ('a.js',b'// it.skip("x");\nconsole.log("test.only");',[])]
for p,data,labels in cases:
    result=extract(p,data)
    assert [r[2] for r in result[5]]==labels,(p,result)
    assert not result[4]
print('checked',len(cases))
