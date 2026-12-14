"""One exact witness per class, across distinct repository names.

For any pivot, a query either differs everywhere or matches at coordinate i.
For the latter a witness must differ from the pivot at i. Retain the index
of such points with i removed. The index has <=16 nodes for three coordinates.
"""
class Index:
    __slots__=('point','item','children')
    def __init__(self,point,item):
        self.point=point;self.item=item;self.children={}
    def add(self,p,item):
        for i,v in enumerate(p):
            if v==self.point[i]:continue
            q=p[:i]+p[i+1:]
            if i in self.children:self.children[i].add(q,item)
            else:self.children[i]=Index(q,item)
    def find(self,p):
        for i,v in enumerate(p):
            if v==self.point[i]:
                child=self.children.get(i)
                return child.find(p[:i]+p[i+1:]) if child else None
        return self.item

class Witnesses:
    def __init__(self):
        self.tables={};self.pairs={}
    def observe(self,label,key,point,item):
        if label in self.pairs:return
        table=self.tables.setdefault(label,{})
        idx=table.get(key)
        if idx is None:
            table[key]=Index(point,item);return
        found=idx.find(point)
        if found is not None:
            self.pairs[label]=[found,item]
            del self.tables[label]
        else:idx.add(point,item)
    def add(self,repo,item):
        _,full,raw,entire=item
        self.observe('same_bytes',(full,entire),(repo,),item)
        self.observe('same_parameterized',full,(repo,entire),item)
        self.observe('same_guard_different_structure',raw,(repo,full),item)
        self.observe('similar_guard_different_structure',None,(repo,full,raw),item)
