from presence import extract
for ext in ['js','jsx','tsx','ts','mjs']:
    def find(data):return extract('example.'+ext,data)[5]
    assert find(b'if (arg && arg.value) { list.push({k, value:arg}); }')[0][4]==[[1,'push','parent']]
    assert find(b'if(x != null) obj.x=x;')[0][2]=='nullish'
    assert find(b'if(x !== null) obj.x=x;')[0][2]=='except_null'
    assert find(b'if(x !== undefined) obj.x=x;')[0][2]=='except_undefined'
    assert find(b'if (x) { result.set(key,x) } else { reset() }')[0][3]
    assert not find(b'if (x) { result.set(key, xx) }')
    assert not find(b'if (x || y) { out.push(x) }')
    assert not find(b'if (x) { function unrelated(){out.push(x)} }')
    # Deliberate lexical false positive: a write unrelated to preserving x.
    assert find(b'if(x) obj.a = x + 1;')
