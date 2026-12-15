from loop_exits import extract
def check(src):
    return extract('example.py',src.encode())
base="""def done():
    while True:
        if result == 0 or attempt >= 4:
            break
    return True"""
assert check(base)[5]==[[1,2,3,4,5,['Eq','GtE'],[],False]]
assert not check(base.replace('return True','return 1'))[5]
assert check(base.replace('return True','if failure: return False\n    return True'))[5][0][6]==['If']
assert not check(base.replace('break','continue'))[5]
assert check('break True (')[4]==1
assert not check('def f():\n    while True:\n        for x in xs:\n            if x: break\n    return True')[5]
assert not check('def f():\n    while True:\n        if x: break\n    return False')[5]

