from helper_shapes import characterize
def probe(body):
    item,=characterize('x.py',('def f():return h()\ndef h():\n '+body).encode())[5]
    return [item[-1],*item[4][3:]]
a=probe('return 2')
b=probe('"description"\n return 2')
c=probe('return 3')
d=probe('return -2')
assert a!=b and a[1:]==b[1:]
assert a[1]!=c[1] and a[2]==c[2]
assert a[2]!=d[2] and a[2]!=probe('return True')[2]
