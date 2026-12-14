from dependency_location import markers,describe,ast
m=markers(ast.parse('''pytest.importorskip("x")
def test_a():
    if flag: importorskip("y")
    assert f()
    pytest.importorskip("z")
def test_b():
    pytest.importorskip("b")
def test_c(x=pytest.importorskip('k')):
    pass
'''))
assert describe([2,4,4],m)==['different_function','module','same_after','same_before']
assert m[1]==[3,'function',2,True,False]
assert m[-1][1]=='module'
assert describe([6,7,7],m)==['different_function','module','same_overlap']
