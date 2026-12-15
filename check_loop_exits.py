from loop_exits import extract
def check(src):
    return extract('example.py',src.encode())
base="""def done():
    while True:
        if result == 0 or attempt >= 4:
            break
    return True"""
assert check(base)[5]==[[1,2,3,4,5,['Eq','GtE'],[],None]]
def no_match(value):
    s=base.replace('    return True',f'    else:\n        return {value}\n    return True')
    return check(s)[5][0]
positive,negative=no_match(True),no_match(False)
assert positive[:-1]==negative[:-1]
assert positive[-1]['tail']=='return_true' and negative[-1]['tail']=='return_false'
assert positive[-1]['syntax']!=negative[-1]['syntax']
assert no_match(1)[-1]['tail']=='Return'
assert not check(base.replace('return True','return 1'))[5]
assert check(base.replace('return True','if failure: return False\n    return True'))[5][0][6]==['If']
assert not check(base.replace('break','continue'))[5]
assert check('break True (')[4]==1
assert not check('def f():\n    while True:\n        for x in xs:\n            if x: break\n    return True')[5]
assert not check('def f():\n    while True:\n        if x: break\n    return False')[5]

