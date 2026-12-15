"""Locate test loops over zip and adjacent structural counterchecks."""
import ast
from bindings import digest
from loop_exits import main
def called(x,n):
    return isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id==n
def extract(path,data):
    r=[path,digest(data),False,0,0,[],0]
    if not all(token in data for token in (b'zip',b'assert',b'test')):return r
    try:
        tree=ast.parse(data)
        for f in ast.walk(tree):
            if not isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)) or not f.name.startswith('test'):continue
            r[3]+=1
            for loop in f.body:
                if not isinstance(loop,ast.For):continue
                it=loop.iter
                if called(it,'enumerate') and it.args:it=it.args[0]
                if not called(it,'zip') or len(it.args)<2:continue
                checks=[s for s in loop.body if isinstance(s,ast.Assert)]
                if not checks:continue
                outside=[x for x in f.body if isinstance(x,ast.Assert)]
                flags=set()
                for s in outside:
                    for x in ast.walk(s.test):
                        if called(x,'len'):flags.add('length')
                if any(k.arg=='strict' and isinstance(k.value,ast.Constant) and k.value.value is True for k in it.keywords):
                    flags.add('strict')
                kinds=[type(a).__name__ for a in it.args]
                r[5].append([f.lineno,loop.lineno,checks[0].lineno,checks[-1].lineno,f.end_lineno,kinds,sorted(flags),len(outside)])
        r[6]=len(r[5])
    except (ValueError,TypeError,SyntaxError,RecursionError,OverflowError,UnicodeError):
        r[4:]=[1,[],0]
    return r
if __name__=='__main__':
    main(extract,'python_subset.txt','zip_test_assertions','Python files from previous nonempty selection. Direct test loops over zip or enumerate(zip), at least two positional inputs and direct assert. intervening_statements means literal strict=True or any direct function-level assert containing len. direct means neither marker. These are syntax markers only, not guarantees, test failures or coverage.')

