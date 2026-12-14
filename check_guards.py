from check_behavior import rows
import behavior
assert rows('py','def retry(x):\n if x: return\n publish()')
assert rows('js','function retry(x){if(x){throw Error()} publish()}')
assert not rows('py','def retry(x):\n if x: log()\n publish()')
assert not rows('py','def retry(x):\n if x:\n  if y: return\n publish()')
def sample(repo,tag,call):
    return [repo,'sha','file','retry',1,2,[tag],[[1,call]],[[2,'return']],repo]
group=[sample('a','approval','approve')]+[sample('b','transfer','publish')]*55+[sample('c','transfer','export')]
assert list(behavior.pairs(group))==list(behavior.pairs(group[::-1]))==[[group[1],group[-1]]]


guard=rows('py','def do_undo(self,x):\n if x: return\n self.cmd_undo()\n self.state.flag = True')
assert guard and 'recovery' in guard[0][3]
assert guard[0][-1]==[[3,'call:cmd_undo'],[4,'write:flag']]
assert rows('js','function doUndo(x){if(x) return; apply()}')

long_path=rows('py','def retry(x):\n if x:\n'+'  work()\n'*9+'  raise ValueError()\n else: return')
assert [12,'throw'] in long_path[0][4]

assert rows('py','def retry(x):\n with lock():\n  if x: return\n  notify()')[0][1:3]==[3,4]
assert rows('py','def retry(x):\n if x:\n  if empty(): raise ValueError()\n  apply()')[0][1:3]==[3,4]
assert not rows('js','function retry(x){if(x) if(y) return; publish();}')
assert behavior.extract('x.py',b'def f(x):\n if x: return\n g()',include_unclassified=True)[5][0][3]==[]
assert not rows('py','def retry(x):\n if x: return\n while active(): publish()')
