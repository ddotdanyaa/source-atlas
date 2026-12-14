"""Static source atlas. Archives are read in memory, never extracted or executed."""
import tempfile, ast, collections, csv, hashlib, io, json, os, re, sys, time, urllib.request, zipfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
SIGNALS={
 'evaluation':r'\b(?:evaluate|evaluator|score|benchmark|validation|metric|eval_set)\w*',
 'transfer':r'\b(?:publish|export|import_artifact|registry|promote|checkpoint|artifact|release)\w*',
 'recovery':r'\b(?:retry|rollback|undo|restore|resume|compensat|idempoten|cancel)\w*',
 'dispatch':r'\b(?:queue|worker|schedule|dispatch|workflow|orchestrat|task_id)\w*',
 'resource':r'\b(?:budget|cost|quota|rate_limit|billing|token_usage)\w*',
 'approval':r'\b(?:approval|authorize|permission|consent|policy|review)\w*',
 'experience':r'\b(?:experience|learn|feedback|memory|skill|optimizer|evolution|mutate)\w*',
 'interface':r'\b(?:render|canvas|dashboard|editor|diagram|viewport|widget)\w*',
 'research':r'\b(?:citation|retriev|provenance|evidence|reference|research|synthesis)\w*'}
RX=re.compile('|'.join('(?P<'+k+'>'+v+')' for k,v in SIGNALS.items()),re.I)
EXT=set('.py .js .jsx .ts .tsx .rs .go .java .kt .rb .cs .cpp .c .scala .swift .php .sh .yaml .yml .toml'.split())
def analyze(path,data):
    if b'\0' in data:return None
    s=data.decode('utf8','replace')
    first={}
    for m in RX.finditer(s):
        if m.lastgroup not in first:first[m.lastgroup]=s.count('\n',0,m.start())+1
        if len(first)==len(SIGNALS):break
    edges=[];defs=errors=0
    if path.endswith('.py'):
        try:
            tree=ast.parse(s)
            local=collections.Counter(n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)))
            for n in ast.walk(tree):
                if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):defs+=1
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and local[n.func.id]==1:
                    edges.append([n.lineno,n.func.id])
        except (ValueError,SyntaxError,RecursionError,OverflowError):errors=1
    return [path,hashlib.sha256(data).hexdigest(),first,defs,errors,edges[:100],len(edges)]
def opaque(data):
    if data.startswith(b'\x00GITCRYPT\x00'):return 'gitcrypt'
    if len(data)<1024 and re.fullmatch(rb'version https://git-lfs\.github\.com/spec/v1\r?\noid sha256:[0-9a-f]{64}\r?\nsize [0-9]+\r?\n?',data):
        return 'lfs_pointer'
    return None

SOURCE_BYTES=160000000
SOURCE_SECONDS=160
DOWNLOAD_TIMEOUT=75
def scan(line):
    host,repo,rev=line.split()
    assert re.fullmatch(r'[\w.-]+/[\w.-]+',repo) and re.fullmatch('[a-f0-9]{40}',rev)
    assert host in ('github.com','codeberg.org')
    url=('https://codeload.github.com/'+repo+'/zip/'+rev if host=='github.com' else 'https://codeberg.org/'+repo+'/archive/'+rev+'.zip')
    meta=dict(repo=repo,sha=rev,host=host,status='error',files=0,read=0,skipped=0,definitions=0,parse_errors=0,calls=0)
    start=time.monotonic()
    try:
        cap=LIMIT_MB*1024*1024
        with tempfile.TemporaryFile() as raw:
            with urllib.request.urlopen(url,timeout=DOWNLOAD_TIMEOUT) as res:
                while data:=res.read(262144):
                    raw.write(data)
                    if raw.tell()>cap:raise ValueError('download limit')
            raw.seek(0)
            z=zipfile.ZipFile(raw)
            meta['extensions']=collections.Counter(Path(x.filename).suffix[:18] for x in z.infolist() if not x.is_dir()).most_common(10)
            if host=='github.com' and z.comment.decode()!=rev:raise ValueError('revision mismatch')
            meta['status']='ok';total=0
            reasons=meta['skip_reasons']=collections.Counter()
            with open('out/'+hashlib.sha256(line.encode()).hexdigest()+'.jsonl','w') as f:
                for x in z.infolist():
                    if x.is_dir():continue
                    meta['files']+=1
                    path=x.filename.partition('/')[2]
                    if Path(path).suffix not in EXT:continue
                    reason=('file_size' if x.file_size>750000 else 'total_size' if total+x.file_size>SOURCE_BYTES else 'elapsed' if time.monotonic()-start>SOURCE_SECONDS else None)
                    if reason:
                        reasons[reason]+=1;meta['skipped']+=1;continue
                    total+=x.file_size
                    data=z.read(x)
                    reason=opaque(data)
                    if reason:
                        reasons[reason]+=1;meta['skipped']+=1;continue
                    item=analyze(path,data)
                    if not item:reasons['no_result']+=1;meta['skipped']+=1;continue
                    meta['read']+=1;meta['definitions']+=item[3];meta['parse_errors']+=item[4];meta['calls']+=item[6]
                    if item[2] or item[5]:print(json.dumps([repo,rev,*item]),file=f)
            if meta['skipped'] or meta['parse_errors'] or not meta['read']:meta['status']='partial'
    except Exception as e:meta.update(status='error',reason=type(e).__name__+' '+str(e)[:80])
    meta['seconds']=round(time.monotonic()-start,2)
    return meta
CORPUS='recheck.txt'
SHARDS=10
LIMIT_MB=512
def main():
    lines=Path(CORPUS).read_text().splitlines()
    if len(set(lines))!=len(lines):raise ValueError('duplicate revision')
    if sys.argv[1]=='merge':
        rows=[json.loads(l) for f in Path('out').glob('summary-*.jsonl') for l in f.read_text().splitlines()]
        keys=[' '.join([x['host'],x['repo'],x['sha']]) for x in rows]
        missing=sorted(set(lines)-set(keys))
        report=dict(expected=len(lines),received=len(rows),missing=missing,status=dict(collections.Counter(x['status'] for x in rows)),totals={k:sum(r[k] for r in rows) for k in ('files','read','skipped','parse_errors','definitions','calls')})
        report['zero_read']=[x['repo']+'@'+x['sha'] for x in rows if not x['read']]
        report['coverage']='incomplete' if missing or any(x['status']!='ok' or not x['read'] for x in rows) else 'within_filter'
        report['metric']='branch_candidates' if analyze.__name__=='extract' else 'local_call_candidates'
        if 'GITHUB_STEP_SUMMARY' in os.environ:
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as log:
                print('Receipt check only. Coverage:',report['coverage'],'Zero reads:',len(report['zero_read']),report['status'],file=log)
        Path('report.json').write_text(json.dumps(report,indent=2))
        print(report['status'],report['totals'])
        if missing or sorted(keys)!=sorted(lines) or not any(x['read'] for x in rows):raise ValueError('incomplete benchmark')
        return
    i=int(sys.argv[1]);Path('out').mkdir(exist_ok=True)
    with ProcessPoolExecutor(2) as pool,open(f'out/summary-{i}.jsonl','w') as f:
        for x in pool.map(scan,lines[i::SHARDS]):
            print(json.dumps(x),file=f,flush=True)
            print(x['repo'],x['status'],x['read'],flush=True)
if __name__=='__main__':main()
