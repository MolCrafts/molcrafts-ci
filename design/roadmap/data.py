# Read the capability tables of docs/roadmap/*.md: every row that has a CPU and a CUDA state.
import re,json,sys,pathlib
D=pathlib.Path(sys.argv[1])
C=[('dft','DFT'),('post-hf','Post-HF'),('excited-states','Excited states'),('semiempirical','Semiempirical'),('force-fields','Force fields'),('electrodes','Electrodes'),('molecular-dynamics','Molecular dynamics'),('sampling','Sampling'),('optimization','Optimization'),('observables','Observables'),('multiscale','Multiscale'),('hartree-fock','Hartree–Fock')]
def plain(t):
    t=re.sub(r'\[([^\]]*)\]\([^)]*\)',r'\1',t); t=re.sub(r'\\\((.*?)\\\)',r'\1',t)
    return re.sub(r'\s+',' ',t.replace('`','').replace('**','').replace('\\|','|').replace('\\','')).strip()
mark={'✓':2,'⚡':2,'◐':1,'○':0}
out=[]
for f,name in C:
    sec='';hd=None;items=[];L=(D/(f+'.md')).read_text().split('\n')
    for i,l in enumerate(L):
        if l.startswith('## '): sec=re.sub(r'^[\d.]+\s*','',l[3:]).strip()
        if not l.startswith('|'): hd=None;continue
        c=[x.strip() for x in re.split(r'(?<!\\)\|',l)[1:-1]]
        if re.match(r'^\|[ :|-]+$',l): continue
        if i+1<len(L) and re.match(r'^\|[ :|-]+$',L[i+1]): hd=c;continue
        if not hd or 'CPU' not in hd or 'CUDA' not in hd: continue
        a,b=(mark.get(c[hd.index(k)][:1]) for k in('CPU','CUDA'))
        if a is None or b is None: continue
        n=next(k for k in('Capability','Rung / functional','Recorder') if k in hd)
        s=0 if a==b==2 else 1 if 2 in(a,b) else 2 if 1 in(a,b) else 3
        items.append([plain(c[hd.index(n)]),s,a,b,plain(sec)])
    items.sort(key=lambda x:x[1]); out.append({'id':f,'name':name,'items':items})
json.dump(out,open('data.json','w'),ensure_ascii=False)
t=[sum(x[1]==s for c in out for x in c['items']) for s in range(4)]
print(t,sum(t),{c['id']:len(c['items']) for c in out}); print([x[0] for c in out for x in c['items'] if len(x[0])>70][:8]); print(out[4]['items'][:4])
