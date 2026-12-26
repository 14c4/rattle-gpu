import sys,os,subprocess,shutil; sys.dont_write_bytecode=True
root,out=sys.argv[1:3]; shutil.rmtree(out,ignore_errors=True); os.makedirs(out)
src=open(root+'/launcher/sum_launch.c').read()
M=[("no check of the stack the driver gives",'    if (stack < GPU_STACK) return refuse("the driver gives each thread too small a stack", "");\n',''),
("stack limit never set",'    TRY(CtxSetLimit(STACK_SIZE_LIMIT, GPU_STACK));\n',''),
("no upper bound on addresses",'given > ((uint64_t)1 << 47) - 4096 || size > ((uint64_t)1 << 47) - 4096 - given','0'),
("no lower bound on addresses",'given < 4096 || ',''),
("alignment check of 4, not 8",'given % 8','given % 4'),
("a failed cuCtxDestroy is ignored",'return error ? error : (uint32_t)destroyed;','return error;'),
("sum written also on error",'if (!error) *sum = call.sum;','*sum = call.sum;'),
("LONGEST one block higher",'- (1 << 15))','- (1 << 15) + 1)'),
("only sum_bytes hash checked",'read_ptx(&call.words_ptx, "sum_words.ptx", SUM_WORDS_SHA256)','read_ptx(&call.words_ptx, "sum_words.ptx", SUM_WORDS_SHA256), error = 0'),
("host reads before last sync", '        TRY(CtxSynchronize());\n    }\n','        if (i + 1 == launches) call->sum = *(const uint64_t *)(uintptr_t)results[launches - 1];\n        TRY(CtxSynchronize());\n    }\n'),]
T=open(root+'/tests/sum_launch/run.py').read()
for k,(what,a,b) in enumerate(M):
    assert src.count(a)==1,(what,src.count(a))
    r=f'{out}/r{k}'; os.makedirs(r+'/launcher'); 
    for d in ('tools','golden','scripts','tests'): os.symlink(f'{root}/{d}',f'{r}/{d}') if d!='tests' else shutil.copytree(f'{root}/tests/sum_launch',f'{r}/tests/sum_launch')
    for f in ('pixel_launch.c','sum_run.c'): shutil.copy(f'{root}/launcher/{f}',f'{r}/launcher/{f}')
    open(r+'/launcher/sum_launch.c','w').write(src.replace(a,b))
    # the repository's own list of wrong versions isn't needed here, only what it asks of the right one
    t=open(r+'/tests/sum_launch/run.py').read(); i=t.index('WRONG = ['); j=t.index('\n]\n',i)+3; t=t[:i]+'WRONG = []\n'+t[j:]
    open(r+'/tests/sum_launch/run.py','w').write(t)
    d=subprocess.run([sys.executable,r+'/tests/sum_launch/run.py',r+'/o'],capture_output=True,text=True)
    bad=[l for l in d.stdout.splitlines() if 'WRONG' in l]
    print(('caught ' if d.returncode else 'MISSED ')+what, '|', bad[:2] or d.stderr[-200:],flush=True)
