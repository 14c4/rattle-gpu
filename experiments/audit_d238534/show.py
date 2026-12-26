import sys,re,os,subprocess,shutil; sys.dont_write_bytecode=True
root,name,k=sys.argv[1],sys.argv[2],int(sys.argv[3]); base=f'{root}/out/fixed/{name}'; src=open(base+'/refused/src/Lib.antt').read()
o=[int(x) for x in re.search(rf"^mir_{k} = \(\d+, \[ (.*?) \]\)$",src,re.M)[1].split(', ')]
print('tail',o[-45:])
unf=re.search(r"^refuses_mir_0 : .*?\n(.*?)refuses_mir_0 = refl",src,re.M|re.S)[1].replace('unfolding bodies_0','unfolding')
uses="\n".join(l for l in src.splitlines() if l.startswith('use Rattle.mir.'))
vs=[('orig',0,0)]+[(f'e{b}_{m}',b,m) for b in map(int,sys.argv[4].split(',')) for m in (1,3,255)]
f=f'{base}/show_{k}'; shutil.rmtree(f,ignore_errors=True); os.makedirs(f+'/src'); shutil.copy(base+'/refused/antt-project.json',f)
t=f"{uses}\nfrom RattlePtx.Statement use decode\nfrom RattleLanguage.Syntax use Function\nfrom std.Option use Option\nfrom std.List use [], ◌∷◌\n"
for n,b,m in vs:
    v=list(o)
    if b: v[-b]=(v[-b]+m)%256
    t+=f"\n{n} : Option Function\n{unf}{n} = decode [ {', '.join(map(str,v))} ]\n"
open(f+'/src/Lib.antt','w').write(t)
def nf(n): 
    d=subprocess.run(['antt','nf',f+'/src/Lib.antt',n],capture_output=True,text=True,env=dict(os.environ,ANTT_CACHE_DIR=f'{root}/out/fixed/cache')); return re.sub(r'(RattleLanguage|std)\.(\w+\.)+','',d.stdout or d.stderr[:600])
import difflib
a=nf('orig'); print(a[-900:])
for n,_,_ in vs[1:]:
    b=nf(n); i=next((i for i in range(min(len(a),len(b))) if a[i]!=b[i]),-1); print(n,'|',a[max(0,i-60):i+60].replace('\n',' '),'=>',b[max(0,i-20):i+60].replace('\n',' '))
