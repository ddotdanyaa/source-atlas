"""Match explicit empty Go literals with helpers gated entirely by a field != nil."""
import expected_fields as base
from expected_fields import lang,ts,parser,pos,get
import hashlib,re
q=ts.Query(lang,'(function_declaration) @fn (call_expression function: (identifier)) @call')
def code(n):return [c for c in n.named_children if c.type!='comment']
def guarded(body):
    body=code(body)
    if len(body)!=1:return None
    tests=code(body[0])
    if tests and re.fullmatch(rb'\w+\.Helper\(\)',tests[0].text):tests=tests[1:]
    if not tests:return None
    names=set();fields=[]
    for stmt in tests:
        if stmt.type!='if_statement' or get(stmt,'initializer') or get(stmt,'alternative'):return None
        c=get(stmt,'condition')
        if c.type!='binary_expression' or get(c,'operator').text!=b'!=':return None
        left,right=get(c,'left'),get(c,'right')
        if left.type=='nil':left,right=right,left
        if right.type!='nil' or left.type!='selector_expression':return None
        names.add(get(left,'operand').text)
        fields.append([get(left,'field').text.decode(),pos(stmt)])
    if len(names)==1:return names.pop(),fields
def extract(path,data):
    r=[path,hashlib.sha256(data).hexdigest(),False,0,0,[],0]
    if not path.endswith('_test.go'):return r
    root=parser.parse(data).root_node
    if root.has_error:
        r[4]=1
        return r
    groups=ts.QueryCursor(q).captures(root)
    functions={}
    for fn in groups.get('fn',[]):
        name=get(fn,'name').text
        if not re.match(rb'(?i)^(assert|check|verify|equal|compare)',name):continue
        if not get(fn,'body'):continue
        guard=guarded(get(fn,'body'))
        if not guard:continue
        params=[]
        for param in code(get(fn,'parameters')):
            params.extend((v.text,get(param,'type').text) for v in param.children_by_field_name('name'))
        for i,(ident,typ) in enumerate(params):
            if ident==guard[0]:
                functions[name]=(fn,i,typ,len(params),guard[1])
                r[3]+=1
    for call in groups.get('call',[]):
        name=get(call,'function').text
        if name not in functions:continue
        fn,i,typ,argc,fields=functions[name]
        args=code(get(call,'arguments'))
        if len(args)!=argc or not args:continue
        a=args[i]
        if a.type!='composite_literal' or get(a,'type').text!=typ or code(get(a,'body')):continue
        r[5].append([pos(fn),fn.end_point.row+1,name.decode(),typ.decode(),i,pos(call),fields])
    r[6]=len(r[5])
    return r
def checks():
    def test(body,arg='C{}'):
        code='package p\ntype C struct{ A,B []int };func check(t *T,w,g C){t.Helper();'+body+'};func run(){check(t,'+arg+',g)}'
        return extract('x_test.go',code.encode())[5]
    guards='if w.A!=nil{f()};if nil!=w.B{g()}'
    assert test(guards)[0][4:]==[1,2,[['A',2],['B',2]]]
    for arg in ['C{A:[]int{}}','D{}','w']:assert not test(guards,arg)
    for extra in [';f()','else{fail()}',';if g.A!=nil{f()}']:assert not test(guards+extra)
    assert not test('if w.A==nil{f()}')
if __name__=='__main__':
    base.main(extract,checks)
