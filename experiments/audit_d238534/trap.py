import sys,json,os; sys.dont_write_bytecode=True
S,root=sys.argv[1:3]; sys.path[:0]=[root+'/tests/refinement',root+'/tools']
import run
m=json.load(open(S+'/ident_out/refinement/add/antt-project.json'))['mounts']; m.pop('RattlePtxFiles')
run.project(S+'/trap','Trap',m); c,r=run.antt(S+'/trap/src',S+'/ident_out/refinement/cache'); print(c,run.accepted(c,r,'Trap')); print(r[-2500:])
