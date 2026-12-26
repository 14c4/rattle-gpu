import sys,re,os; sys.dont_write_bytecode=True
root=sys.argv[1]; sys.path[:0]=[root+'/tests/refinement',root+'/tools']
import run
def one(proved,name,mir,want):
    M=run.Mir(f'{proved}/{mir}.mir'); names={i:n for n,(i,_) in M.functions.items()}
    t=open(f'{proved}/{name}.antt').read(); m=re.search(r'runs_kernel \S+ \S+ tables claims "(\w+)" "(\w+)"',t)
    f=[x for x in run.functions_in(t) if x.name==m[2]][0]; print(name,m[1],m[2],'->',names[f.id],'OK' if names[f.id]==want else 'MISMATCH')
for k in('rows','columns'):
    if os.path.exists(f'{root}/out/blur/proved/{k}.antt'): one(f'{root}/out/blur/proved',k,'blur/blur',f'blur::{k}')
import subprocess
for w,entry in(('f32_pixel','pixel_f32'),('bvh_pixel','tree_proved')):
    d=f'{root}/out/{w}'
    if os.path.exists(d+'/optimized.mir'):
        os.makedirs(d+'/id',exist_ok=True)
        subprocess.run([root+'/build/rattle-ptx','--verdict',d+'/optimized.mir','--kernel','single::pixel_kernel','--entry',entry,'--output',d+'/id/k.ptx','--proof',d+'/id/k.antt'],check=True)
        import shutil; shutil.copy(d+'/optimized.mir',d+'/id/o.mir'); one(d+'/id','k','o','single::pixel_kernel')
        g={'f32_pixel':'optimized_f32','bvh_pixel':'tree_proved'}[w]; print('  committed PTX same:',open(d+'/id/k.ptx').read()==open(f'{root}/kernels/{w}/gpu/{g}.ptx').read())
