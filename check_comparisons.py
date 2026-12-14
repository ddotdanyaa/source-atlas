import guards
def check(ext,src):
    row=guards.extract('x.'+ext,src.encode())
    assert row[3:5]==[1,0] and row[-1]==1,row
    return row[5][0]
body='if count > 100 and count < 150:\n    remember(count)\n    return compute(count, "value")\nelse:\n    return None'
a=check('py',body)
b=check('py',body.replace('count','n'))
c=check('py',body.replace('return None','return True'))
d=check('py',body.replace('150','155'))
e=check('py',body.replace('compute','reverse'))
assert a[4:6]==b[4:6] and a[6:]!=b[6:]
assert a[4]==c[4] and a[6]==c[6] and a[5]!=c[5]
assert a[4]!=d[4] and a[5]!=e[5]
assert guards.extract('x.py',b'if (broken:\n return 1')[-1]==0
for ext in ['js','jsx','mjs','ts','tsx','go','rs','java']:
    clause='if (number > 100 && number < 150) { remember(number); return compute(number, "value"); } else { return "other"; }'
    if ext=='java':clause='class X { String f(int number){'+clause+'} }'
    if ext=='go':clause='package a\nfunc f(number int) string {'+clause+'}'
    if ext=='rs':clause='fn f(number:i32) {'+clause+'}'
    check(ext,clause)
print('nine extensions; rename, literal, call and else controls passed')
