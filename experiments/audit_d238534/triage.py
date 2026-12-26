import sys,re,os,shutil,subprocess; sys.dont_write_bytecode=True
root,name,k=sys.argv[1:4]; base=f'{root}/out/fixed/{name}'; src=open(base+'/refused/src/Lib.antt').read()
head=src[:src.index("-- The function that is changed, and all of them.")]+src[src.index("-- MIR with one byte changed:"):src.index("\nbodies_0 : ")]
body=re.search(rf"^bodies_{k} : .*?\n  \]\n",src,re.M|re.S)[0]
unf=re.search(rf"^refuses_mir_{k} : .*?\n(.*?)refuses_mir_{k} = refl",src,re.M|re.S)[1]
f=f'{base}/tri_{k}'; shutil.rmtree(f,ignore_errors=True); os.makedirs(f+'/src'); shutil.copy(base+'/refused/src/Alike.antt',f+'/src'); shutil.copy(base+'/refused/antt-project.json',f)
def ask(n,e): return f"\n{n} : List Bool\n{unf}{n} = map {e} bodies_{k}\n"
open(f+'/src/Lib.antt','w').write(head+"\n"+body+ask('said','(λ change. accepts_those (has_id (id_of change)) (with_change change) Given.types tables claims)')+ask('fine','is_fine'))
def nf(n):
    d=subprocess.run(['antt','nf',f+'/src/Lib.antt',n],capture_output=True,text=True,env=dict(os.environ,ANTT_CACHE_DIR=f'{root}/out/fixed/cache')); 
    if d.returncode: print(d.stderr[:1500]); sys.exit()
    return re.findall(r'\b(true|false)\b',d.stdout)
a,b=nf('said'),nf('fine'); mirs={int(i):[int(x) for x in v.split(', ')] for i,v in re.findall(r"^mir_(\d+) = \(\d+, \[ (.*?) \]\)$",src,re.M)}
items=re.findall(r"\((\d+), \[ ([\d, ]+) \], (\w+(?: \w+)?)\)",body); assert len(items)==len(a)==len(b),(len(items),len(a),len(b))
for (i,v,_),x,y in zip(items,a,b):
    if x!=y:
        v=[int(q) for q in v.split(', ')]; o=mirs[int(i)]; at=[q for q in range(len(o)) if o[q]!=v[q]][0]; print(name,'fn',i,'from end',len(o)-at,'byte',o[at],'->',v[at],'checker',x,'alike',y)
