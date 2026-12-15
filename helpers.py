"""Static local call candidates, grouping identical callers by helper syntax."""
import ast, collections, symtable
from bindings import digest, run

class Direct(ast.NodeVisitor):
    def __init__(self):
        self.calls={}
    def visit_Call(self,n):
        if isinstance(n.func,ast.Name):
            self.calls.setdefault(n.func.id,n.lineno)
        self.generic_visit(n)
    def visit_Lambda(self,n): pass
    visit_FunctionDef=visit_AsyncFunctionDef=visit_ClassDef=visit_ListComp=visit_SetComp=visit_DictComp=visit_GeneratorExp=visit_Lambda

def candidates(path,data):
    if b'\0' in data:return
    result=[path,digest(data),False,0,0,[],0]
    try:
        tree=ast.parse(data)
        funcs=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        result[3]=len(funcs)
        if len(funcs)<2:return result
        frequency=collections.Counter(n.name for n in funcs)
        targets={n.name:n for n in funcs if frequency[n.name]==1}
        scopes={(s.get_name(),s.get_lineno()):s for s in symtable.symtable(data,'candidate.py','exec').get_children()}
        lines=data.replace(b'\r\n',b'\n').replace(b'\r',b'\n').split(b'\n')
        cache={}
        for name,f in targets.items():
            scope=scopes.get((name,f.lineno))
            if not scope:continue
            direct=Direct()
            for statement in f.body:direct.visit(statement)
            start=min([f.lineno]+[x.lineno for x in f.decorator_list])
            for called,line in direct.calls.items():
                if called==name or called not in targets:continue
                sym=scope.lookup(called)
                if not sym.is_global() or sym.is_assigned():continue
                target=targets[called]
                if called not in cache:cache[called]=digest(ast.dump(target).encode())
                body=digest(b'\n'.join(lines[start-1:f.end_lineno]))
                result[5].append([start,f.end_lineno,body,digest(called.encode()),[line,target.lineno,target.end_lineno],cache[called]])
        result[6]=len(result[5])
    except (ValueError,TypeError,SyntaxError,RecursionError,OverflowError,UnicodeError,KeyError):
        result[4:]=[1,[],0]
    return result

if __name__=='__main__':
    run(candidates,'module_function_references',limits='LF-normalized callers and helper ASTs. Direct bare calls in top-level function bodies only. Skips comprehensions and nested scopes. Rebinding and runtime reachability unknown. Changed ASTs include docstrings.')

