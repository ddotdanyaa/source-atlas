"""Characterize differences without equating a shape with behavior."""
import ast,copy
from helpers import candidates, digest, run

class Literals(ast.NodeTransformer):
    def visit_Constant(self,node):
        return ast.Constant(value=type(node.value).__name__)

def fingerprint(node):
    return digest(ast.dump(node).encode())

def characterize(path,data):
    r=candidates(path,data)
    if not r or not r[5]:return r
    nodes={n.lineno:n for n in ast.parse(data).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    seen={}
    for item in r[5]:
        loc=item[4]
        pos=loc[1]
        if pos not in seen:
            node=nodes[pos]
            assert fingerprint(node)==item[5]
            if ast.get_docstring(node,clean=False) is not None:node.body=node.body[1:]
            seen[pos]=[fingerprint(node),fingerprint(Literals().visit(copy.deepcopy(node)))]
        loc.extend(seen[pos])
    return r
if __name__=='__main__':
    run(characterize,'helper_shapes','helper_subset.txt','Selected revision subset. Removing only first helper docstring, then masking constant values by type. Not runtime equivalence.')

