import re,sys,glob,os
for p in sorted(glob.glob(sys.argv[1]+'/*.antt')):
    t=open(p).read(); L=[]
    for c in re.findall(r"^abbrev pub claim_\d+ : Claim\n.*?^\}\n",t,re.M|re.S):
        i=re.search(r"^  id = (\d+);",c,re.M)[1]; g=re.search(r"^  generic_args = (.*?);\n",c,re.M|re.S)[1]; L.append((i,g))
    d=len(L)-len(set(L)); print(os.path.basename(p),len(L),'DUP' if d else 'ok',end='; ')
