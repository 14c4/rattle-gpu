"""Asks rattle-ptx for kernel `line`, hands it in as the proof of `add`, with the PTX names changed to add's. Does the repository's gate notice?"""
import sys,os,re,subprocess,shutil; sys.dont_write_bytecode=True
root,out=sys.argv[1:3]; sys.path[:0]=[root+'/tests/refinement',root+'/tools']
import run
pv=out+'/proved'; shutil.rmtree(out,ignore_errors=True); os.makedirs(pv+'/integers')
shutil.copy(root+'/out/proved/integers/integers.mir',pv+'/integers/integers.mir')
subprocess.run([root+'/build/rattle-ptx','--kernel','integers::half','--entry','add','--output',pv+'/add.ptx','--proof',pv+'/add.antt','--verdict',pv+'/integers/integers.mir'],check=True)
for f in('add.ptx','add.antt'):
    t=open(pv+'/'+f).read().replace('integers__half_','integers__add_').replace('integers::half','integers::add'); open(pv+'/'+f,'w').write(t)
print(open(pv+'/add.ptx').read())
sys.argv=['run.py',pv,out+'/refinement','add']; run.main()
