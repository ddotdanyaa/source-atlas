import behavior as b
def rows(ext,data):
    return b.extract('x.'+ext,data.encode())[5]
assert rows('py','def retry(x):\n if x: return False\n else: return True')
assert not rows('py','def f(x):\n # approval retry\n if x: return False\n else: return True')
assert not rows('py','def retry(x):\n if x: return True\n else: return True')
assert rows('js','function review(x){ if(x){publish()}else{cancel()} }')
for ext in b.grammar:rows(ext,'')

