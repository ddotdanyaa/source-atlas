"""Account for every archive entry in the zero-read control set. Never execute upstream files."""
from pathlib import Path
import collections,concurrent.futures,hashlib,json,re,tempfile,urllib.request,zipfile

link=re.compile(r'https?://github\.com/([a-z0-9-]{1,39}/[a-z0-9_.-]{1,104})(?=[/\s#?)\]>"\']|$)',re.I)
def references(s):
    for i,line in enumerate(s.splitlines(),1):
        for m in link.finditer(line):
            ref=m[1].lower().rstrip('.').removesuffix('.git')
            if not ref.endswith('/'):yield ref,i

def kind(path):
    p=Path(path)
    ext=p.suffix.lower()
    if path.startswith('.github/workflows/') and ext in ('.yml','.yaml'):return 'workflow'
    if p.name.lower()=='skill.md':return 'skill'
    if ext=='.ipynb':return 'notebook'
    if ext in ('.zip','.skill','.gz','.tgz','.jar','.tar'):return 'archive'
    if ext in ('.md','.rst','.mdx','.txt'):return 'doc'
    if ext in ('.py','.sh','.bash','.ps1','.js','.go','.ts','.java','.rs','.rb','.cpp','.c','.kt','.cs','.swift','.scala','.php','.lua','.ex','.hs','.jl','.dart','.zig'):return 'source'
    if ext in ('.yaml','.yml','.json','.jsonl','.toml'):return 'data'
    return 'other'

def index(z):
    budget=96*1024**2
    for member in z.infolist():
        if member.is_dir():continue
        path=member.filename.partition('/')[2]
        typ=kind(path)
        row=dict(path=path,kind=typ,bytes=member.file_size,crc=member.CRC)
        if typ in ('doc','skill','workflow','notebook','source'):
            if member.file_size>min(budget,8*1024**2):
                row['skip']='size'
            else:
                budget-=member.file_size
                b=z.read(member)
                row['sha256']=hashlib.sha256(b).hexdigest()
                if typ=='notebook':
                    try:
                        cells=json.loads(b)['cells']
                        row['code_cells']=sum(c.get('cell_type')=='code' for c in cells)
                    except (ValueError,TypeError,KeyError,AttributeError,RecursionError):row['skip']='notebook_format'
                elif typ in ('doc','skill'):
                    row['refs']=list(references(b.decode('utf8','replace')))
        yield row

def scan(item):
    repo,sha,expected=item
    row=dict(repo=repo,sha=sha,expected=expected)
    try:
        assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo) and re.fullmatch(r'[a-f0-9]{40}',sha)
        with tempfile.TemporaryFile() as raw:
            with urllib.request.urlopen('https://codeload.github.com/'+repo+'/zip/'+sha,timeout=60) as r:
                while b:=r.read(262144):
                    raw.write(b)
                    if raw.tell()>512*1024**2:raise ValueError('archive limit')
            raw.seek(0)
            with zipfile.ZipFile(raw) as z:
                if z.comment!=sha.encode():raise ValueError('wrong version')
                files=list(index(z))
                if len(files)!=expected:raise ValueError('changed file count')
                row['files']=files
                row['counts']=dict(collections.Counter(x['kind'] for x in files))
    except Exception as e:row['error']=type(e).__name__+' '+str(e)[:100]
    return row

if __name__=='__main__':
    allowed=set(Path('corpus.txt').read_text().splitlines())
    jobs=[(x['repo'],x['sha'],x['files']) for f in Path('baseline').rglob('summary-*.jsonl') for x in map(json.loads,f.open()) if not x['read'] and x['host']=='github.com']
    assert len(set(jobs))==len(jobs)==65 and all('github.com '+r+' '+s in allowed for r,s,_ in jobs)
    errors=0
    with concurrent.futures.ThreadPoolExecutor(4) as pool,open('inventory.jsonl','w') as f:
        for x in pool.map(scan,sorted(jobs)):
            print(json.dumps(x),file=f,flush=True)
            errors+=int('error' in x)
    if errors:raise ValueError(f'{errors} incomplete archives')

