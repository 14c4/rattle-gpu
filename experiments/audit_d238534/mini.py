"""Own mutations of PTX model-independent things: does AnTT reject PTX files altered in ways wrong_files.py doesn't try? For `double`."""
import sys,os,re,shutil,json; sys.dont_write_bytecode=True
S,root=sys.argv[1:3]; sys.path[:0]=[root+'/tests/refinement',root+'/tools']
import run
run.MOUNTS.update(json.load(open(root+'/out/refinement/theorem/antt-project.json'))['mounts'],RattlePtx=root+'/out/refinement/theorem')
P=run.Proof(root+'/out/proved','double','double/double','double'); out=S+'/mini'; shutil.rmtree(out,ignore_errors=True)
p=P.ptx
V={'as it is':p,
'tab for spaces':p.replace('    ld.u32','\tld.u32',1),
'CRLF':p.replace('\n','\r\n'),
'NUL at the end':None,
'comment with backslash':p.replace('// double::double','// double::double \\',1),
'comment to end of file without newline':p.rstrip('\n')+'\n// x',
'sm_89 target':p.replace('sm_75','sm_89'),
'version 7.0':p.replace('.version 8.5','.version 7.0'),
'second entry':p+p[p.index('.visible .entry'):].replace('entry double','entry double2'),
'.visible on the func':p.replace('\n.func','\n.visible .func',1),
'pragma':p.replace('.address_size 64\n','.address_size 64\n.pragma "nounroll";\n'),
'mul.lo.s64 for mul.lo.u64':p.replace('mul.lo.u64','mul.lo.s64'),
'ld.global':p.replace('ld.u32 ','ld.global.u32 ',1),
'uppercase entry param order':p.replace('ld.param.b64 %rd1, [p0];\n    ld.param.b64 %rd2, [p1];','ld.param.b64 %rd1, [p1];\n    ld.param.b64 %rd2, [p0];')}
for k,(w,t) in enumerate(V.items()):
    if t is None: continue
    if w!='as it is' and t==p: print('no change:',w); continue
    try: f=P.lay_out(f'{out}/{k}',t)
    except AssertionError as e: print(w,'| the script refuses:',str(e)[:60]); continue
    except Exception as e: print(w,'| the script stops:',type(e).__name__,str(e)[:60]); continue
    c,r=run.antt(f+'/src',root+'/out/refinement/cache'); print(w,'|','ACCEPTED' if run.accepted(c,r,'Proof') else 'refused',sorted(set(re.findall(r'in `(entry_theorem|theorem|accepted)`',r))))
