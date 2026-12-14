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

