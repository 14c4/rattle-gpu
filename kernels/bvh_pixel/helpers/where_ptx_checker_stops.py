#!/usr/bin/env python3
"""Where refinement/'s checker stops in the code of a proof that AnTT refuses, by a changed copy of Checker.antt. For debugging alone.

usage: where_ptx_checker_stops.py FOLDER CLAIM

FOLDER is a proof's, beside `theorem`: experiments/bvh_speed/prove_ptx.py leaves out/bvh_speed/ptx_proofs/tree_8, and claim 2 is the function that matters there.
It changes the checker's text by search and replace, so a change to refinement/src/Checker.antt can break it. Takes about 15 seconds.
"""
import sys,re,json,os,shutil,subprocess
root=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
d,n=os.path.abspath(sys.argv[1]),sys.argv[2]
S=root+'/out/bvh_pixel/where'; os.makedirs(S,exist_ok=True)
D=S+'/dbg'; shutil.rmtree(D,ignore_errors=True); os.makedirs(D+'/lib/src'); os.makedirs(D+'/p/src')
for f in ('Syntax','Text','Machine','Abi','Names','Statement','Thread'): shutil.copy(f'{root}/refinement/src/{f}.antt',D+'/lib/src/')
c=open(root+'/refinement/src/Checker.antt').read()
c=c.replace("  refused : Left\n","  refused : Left\n  wrong : ℕ → Left\n",1)
i=c.index("abbrev pub goes_on :"); j=c.index("abbrev pub is_label :")
b=c[i:j]
b=b.replace("  | refused ↦ refused\n","  | refused ↦ refused\n  | wrong n ↦ wrong n\n")
b=b.replace("continues _ refused = refused","continues _ refused = refused\ncontinues _ (wrong n) = wrong n").replace("join _ refused _ = refused\n","join _ refused _ = refused\njoin _ (wrong n) _ = wrong n\njoin _ (leads _ _) (wrong n) = wrong n\n").replace("merge refused _ = refused\n","merge refused _ = refused\nmerge (wrong n) _ = wrong n\nmerge (leads _ _) (wrong n) = wrong n\n").replace("enclose _ refused = refused","enclose _ refused = refused\nenclose _ (wrong n) = wrong n")
c=c[:i]+b+c[j:]
c=c.replace("loops _ refused = refused\n","loops _ refused = refused\nloops _ (wrong n) = wrong n\n")
i=c.index("      pub runs : Environment"); j=c.index("      -- The arms of a `switch`")
c=c[:i]+re.sub(r"\brefused\b","(wrong (length instructions))",c[i:j])+c[j:]
i=c.index("    abbrev pub branches :"); j=c.index("    abbrev pub whole_load :",i); c=c[:i]+re.sub(r"\brefused\b","(wrong (length instructions))",c[i:j])+c[j:]
for name,end in (("    abbrev pub enters :","    -- A function with a frame first"),("    abbrev pub begins_frame :","    -- `places` has the registers for each")):
    i=c.index(name); j=c.index(end,i); c=c[:i]+c[i:j].replace("→ Bool","→ Left").replace("false","(wrong 999999)")+c[j:]
i=c.index("abbrev pub makes_zeros :"); j=c.index("makes_zeros _ _ _ _ _ _ _ = false")
b=c[i:j]; p=b.index("    same_by compare_instructions first"); e=b[p:].rstrip(); assert e.endswith("&& next rest)))))))")
c=c[:i]+b[:p].replace("→ Bool","→ Left")+"    cond ("+e.strip().replace(" && next rest)))))))",")))))))) (next rest) (wrong 777777)\n").replace("(wide_dummy","")+c[j:].replace("makes_zeros _ _ _ _ _ _ _ = false","makes_zeros _ _ _ _ _ _ _ = (wrong 777777)",1)
i=c.index("abbrev pub begins_zeros :"); i=c.rindex("\n",0,i)+1; j=c.index("\n\n",i); c=c[:i]+c[i:j].replace("→ Bool","→ Left").replace("false","(wrong 888888)")+c[j:]
i=c.index("    abbrev pub accepts_in :"); j=c.index("-- Each function does what its MIR says, if",i)
c=c[:i]+"""    abbrev pub stops_in : Environment → List Concrete → List Bool × Left
    stops_in environment parameters = ([ all is_some environment,
      all (λ type. is_some (type_layout (context types environment) type)) (part.mir.result ∷ local_types part.mir),
      are_homes types environment (local_types part.mir) places,
      regions_fit part.code.frame (regions environment) ],
      begins_frame
            (begins_zeros part.code places (length (local_types part.mir))
              (zeros_of places (length (local_types part.mir)))
              (enters environment 0 part.code.parameters parameters λ instructions.
                  runs environment (regions environment, []) part.mir.body instructions))
            part.code.body)

    abbrev pub stops : List Bool × Left
    stops = elim (environment_of part) [
      | none ↦ ([], refused)
      | some environment ↦ elim (traverse (concrete_type x86_64 environment) part.mir.parameters) [
        | none ↦ ([ false ], refused)
        | some parameters ↦ stops_in environment parameters
      ]
    ]
"""
c=c.replace("    by_turns none _ _ = refused","    by_turns none _ instructions = (wrong (length instructions))").replace("    copies_all none _ _ = refused","    copies_all none _ instructions = (wrong (length instructions))").replace("    keeps _ _ _ _ _ _ = refused","    keeps _ _ _ _ _ instructions = (wrong (length instructions))")
c=c.replace("  wrong : ℕ → Left\n","  wrong : ℕ → Left\n  odd : ℕ → Local → Rvalue → List Bool → List (Tree Home) → List Ty → Left\n",1)
for w in ("continues _ (wrong n) = wrong n","enclose _ (wrong n) = wrong n","loops _ (wrong n) = wrong n"):
    c=c.replace(w,w+"\n"+w.replace("(wrong n)","(odd n a b x y z)").replace("wrong n","odd n a b x y z"))
c=c.replace("  | wrong n ↦ wrong n\n","  | wrong n ↦ wrong n\n  | odd n a b x y z ↦ odd n a b x y z\n")
for w in ("join _ (wrong n) _ = wrong n\n","join _ (leads _ _) (wrong n) = wrong n\n","merge (wrong n) _ = wrong n\n","merge (leads _ _) (wrong n) = wrong n\n"):
    c=c.replace(w,w+w.replace("(wrong n)","(odd n a b x y z)").replace("wrong n","odd n a b x y z"))
c=c.replace("          | none ↦ by_turns (joining_of environment to offset variant sources) next instructions\n          | some making","""          | none ↦ elim (joining_of environment to offset variant sources) [
            | some it ↦ by_turns (some it) next instructions
            | none ↦ odd (length instructions) to (Syntax.construct (get_or (local_types part.mir) to Ty.bool) variant sources) (why environment to offset variant sources) (homes_of sources) (types_in_order sources) ]
          | some making""",1)
c=c.replace("    -- What the code does for a local in the frame.\n","""    abbrev pub homes_of : List Operand → List (Tree Home)
    homes_of [] = []
    homes_of (copy l ∷ r) = get_or places l unknown ∷ homes_of r
    homes_of (_ ∷ r) = unknown ∷ homes_of r

    abbrev pub types_in_order : List Operand → List Ty
    types_in_order [] = []
    types_in_order (copy l ∷ r) = get_or (local_types part.mir) l Ty.bool ∷ types_in_order r
    types_in_order (_ ∷ r) = Ty.bool ∷ types_in_order r

    abbrev pub why : Environment → (to offset variant : ℕ) (sources : List Operand) → List Bool
    why environment to offset variant sources = elim (bind (get_elem? (local_types part.mir) to) (concrete (context types environment))) [
      | none ↦ []
      | some type ↦ elim (variant_fields types type variant) [
        | none ↦ [ false ]
        | some fields ↦ [ true, has_fields types type, is_bare types type, is_some (own_frame),
            is_some (bind (layout_of (declaring types) type) λ layout. all_parts environment to (block layout.align layout.size) fields sources),
            is_some (bind (layout_of (declaring types) type) λ layout. all_leaves_of types (block layout.align layout.size) fields 0 (read_all types environment places sources)),
            have_no_tags types fields (read_all types environment places sources), have_no_loose_nans (read_all types environment places sources) ] ] ]

    -- What the code does for a local in the frame.
""",1)
lf=c[c.index("pub data Left : Type 0 where"):]; lf=lf[:lf.index("\n\n")]; c=c.replace(lf,"",1); k=c.index("abbrev pub makes_zeros :"); c=c[:k]+lf+"\n\n"+c[k:]
a=c.index("      runs _ _ (seq Syntax.unreachable _)"); b=c.index("      -- The arms of a `switch`",a); c=c[:a]+c[a:b].replace("runs _ _ _ _ = (wrong (length instructions))","runs _ _ _ instructions = (wrong (length instructions))")+c[b:]
ls=c.split("\n"); start=next(i for i,l in enumerate(ls) if l.startswith("abbrev pub goes_on :"))
for i in range(start,len(ls)):
    l=ls[i]
    if re.search(r"(↦|=) refused\b",l) and not re.search(r"^\s*\| refused ↦ refused|\brefused\b.* = refused",l) or re.search(r"^\s+refused$",l) or l.rstrip().endswith("(leads none exits) refused") or "(leads none []) refused" in l:
        ls[i]=re.sub(r"\brefused\b(?!.*\brefused\b)",f"(wrong {5000000+i+1})",l)
c="\n".join(ls)
open(D+'/lib/src/Checker.antt','w').write(c)
open(D+'/lib/src/Lib.antt','w').write("".join(f"pub mod {f}\n" for f in ('Syntax','Text','Machine','Abi','Names','Statement','Thread','Checker')))
m=json.load(open(os.path.dirname(d)+'/theorem/antt-project.json')); m['name']='RattlePtx'
json.dump(m,open(D+'/lib/antt-project.json','w'))
t=open(f'{d}/src/Lib.antt').read()
k=t.index('abbrev pub claims : List Claim'); tb=t.index('abbrev pub tables : List Table'); te=t.index('\n\n',tb)
unf=t[t.index('unfolding '):]; unf=unf[:unf.index('\naccepted = ')]
head=t[:k]+t[k:tb]+t[tb:te]
head=re.sub(r'from RattlePtx\.(Entry|Proved) use[^\n]*\n','',head)
extra="""from Prim.Native.Nat use ℕ
use RattlePtx.Checker
from RattlePtx.Checker use Places
from RattlePtx.Statement use Part, decode_function, decode_types
from RattlePtx.Syntax use Function
from RattleLanguage.Syntax use FunctionId
from RattleLanguage.Types use Concrete
from RattleLanguage.Options use bind
from std.Option use Option
from std.Bool use Bool, false

pub record Claim : Type 0 where
  pub id : FunctionId
  pub generic_args : List Concrete
  pub code : Function
  pub places : Places

"""
q=head.index('-- ',head.index('abbrev pub claim_0')-400) if 0 else head.rindex('\n-- ',0,head.index('abbrev pub claim_0'))
head=head[:q]+'\n'+extra+head[q:]
tail="""

abbrev pub part_of : Claim → Option Part
part_of claim = bind (decode_function Given.functions claim.id) λ mir.
    some (record { id = claim.id; generic_args = claim.generic_args; mir = mir; code = claim.code })

abbrev pub parts_of : List Claim → Option (List Part)
parts_of [] = some []
parts_of (first ∷ rest) = bind (part_of first) λ part. bind (parts_of rest) λ others. some (part ∷ others)

the_answer : List Bool × Checker.Left
"""+unf+"""
the_answer = elim (parts_of claims) [ | none ↦ ([], Checker.refused)
  | some parts ↦ elim (part_of claim_%s) [ | none ↦ ([ false ], Checker.refused)
    | some part ↦ Checker.stops (decode_types Given.types) tables parts part claim_%s.places ] ]
"""%(n,n)
open(D+'/p/src/Lib.antt','w').write(head+tail)
pm=json.load(open(f'{d}/antt-project.json')); pm['mounts']['RattlePtx']=D+'/lib'; json.dump(pm,open(D+'/p/antt-project.json','w'))
r=subprocess.run(['antt','nf','--whole','--step-limit','4000000000',D+'/p/src/Lib.antt','the_answer'],capture_output=True,text=True)
print((r.stdout+r.stderr)[-3000:] if len(sys.argv)<4 else '')
m=re.search(r'(?:wrong|odd) (\d+)',r.stdout)
if m and int(m[1])>=700000: print(open(D+'/lib/src/Checker.antt').read().split('\n')[int(m[1])-5000001-12:int(m[1])-5000001+3]) if int(m[1])>5000000 else print(m[0])
elif m:
    b=re.search(r'abbrev pub claim_%s : Claim.*?    body = \[\n(.*?)\n    \];'%n,t,re.S)[1].split('\n')
    k=len(b)-int(m[1]); print('stops at instruction',k,'of',len(b)); print('\n'.join(b[max(0,k-6):k+14]))
