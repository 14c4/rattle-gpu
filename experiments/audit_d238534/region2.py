import sys; exec(open(sys.argv[2]).read().split("scan(root+'/out/proved'")[0])
bad.clear()
scan(root+'/out/proved',run.PROOFS); a=len(seen); print('run.PROOFS distinct',a)
scan(root+'/out/proved',[(n,'sums/sums',n) for n in('sum_bytes','sum_words')]); print('+sums',len(seen))
scan(root+'/out/blur/proved',[(n,'blur/blur',n) for n in('rows','columns')]); print('+blur',len(seen)); 
print(sorted({(b[1].rsplit('_',1)[0],b[3],b[5]) for b in bad}))
print([ (b[0],b[1]) for b in bad if b[0] in('rows','columns')])
