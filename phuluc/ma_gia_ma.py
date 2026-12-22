import re,glob,sys,os,json
sys.path.insert(0,'code/phuluc')
from kho import ROOTS
def enc_fn(repo,path,line):
    """tên hàm bao quanh dòng (Rust/C/py), None nếu không thấy"""
    try: S=open(os.path.join(ROOTS[repo],path),encoding='utf8',errors='replace').read().split('\n')
    except Exception: return None
    for i in range(min(line,len(S))-1,-1,-1):
        m=re.match(r'\s*(?:pub(?:\([^)]*\))?\s+)?(?:const\s+)?(?:unsafe\s+)?(?:async\s+)?(?:extern\s+"C"\s+)?fn\s+(\w+)',S[i]) or re.match(r'\s*def\s+(\w+)',S[i]) or re.match(r'^[\w\s\*]+?\b(\w+)\s*\([^;]*$',S[i]) if path.endswith(('.c','.h')) else re.match(r'\s*(?:pub(?:\([^)]*\))?\s+)?(?:const\s+)?(?:unsafe\s+)?(?:async\s+)?(?:extern\s+"C"\s+)?fn\s+(\w+)',S[i]) or re.match(r'\s*def\s+(\w+)',S[i])
        if m: return m.group(1)
    return None
R={}
for f in sorted(glob.glob('chapters/ch*/main.tex'),key=lambda p:int(re.search(r'ch(\d+)',p).group(1))):
    ch=int(re.search(r'ch(\d+)',f).group(1)); L=open(f,encoding='utf8').read().split('\n')
    algs=[];figs=[];codes=[]
    i=0
    while i<len(L):
        l=L[i]
        if '\\begin{algorithm}' in l:
            j=i
            while '\\end{algorithm}' not in L[j]: j+=1
            blk='\n'.join(L[i:j+1])
            cap=re.search(r'\\caption\{(.*?)\}\s*\n',blk,re.S); lab=re.search(r'\\label\{(alg:[^}]*)\}',blk)
            src=re.findall(r'\\nguonalg\{(\w+)\}\{([^}]*)\}\{(.*)\}\{(\d+)\}',blk)
            algs.append(dict(dong=i+1,nhan=lab.group(1) if lab else '?',ten=' '.join(cap.group(1).split())[:70] if cap else '?',nguon=[(a,b,int(d)) for a,b,c,d in src],sodong=j-i))
            i=j
        elif '\\begin{figure}' in l:
            j=i
            while '\\end{figure}' not in L[j]: j+=1
            blk='\n'.join(L[i:j+1])
            src=re.findall(r'\\nguondn\{(\w+)\}\{([^}]*)\}\{(.*)\}\{(\d+)\}',blk)
            lab=re.search(r'\\label\{(fig:[^}]*)\}',blk)
            luu=('ifblock' in blk or 'flowstep' in blk or 'decision' in blk)
            if src or luu: figs.append(dict(dong=i+1,nhan=lab.group(1) if lab else '?',nguon=[(a,b,int(d)) for a,b,c,d in src],luudo=luu))
            i=j
        elif 'begin{minted}' in l:
            j=i
            while 'end{minted}' not in L[j]: j+=1
            k=j+1; src=[]
            while k<len(L) and L[k].startswith('\\nguonma'):
                m=re.match(r'\\nguonma(?:tiep)?\{(\w+)\}\{([^}]*)\}\{(\d+)\}',L[k]); src.append((m.group(1),m.group(2),int(m.group(3)))); k+=1
            if src: codes.append(dict(dong=i+1,sodong=j-i-1,nguon=src,than='\n'.join(L[i+1:j])))
            i=j
        i+=1
    R[ch]=(algs,figs,codes)
json.dump({k:[v[0],v[1],[{x:y for x,y in c.items() if x!='than'} for c in v[2]]] for k,v in R.items()},open('/dev/null','w'),ensure_ascii=False)
print("== A. GIẢ MÃ -> MÃ TRÍCH")
na=ok=0
for ch,(algs,figs,codes) in R.items():
    for a in algs:
        na+=1
        if not a['nguon']: print(f"ch{ch} {a['nhan']}: KHÔNG có \\nguonalg | {a['ten']}"); continue
        for repo,path,line in a['nguon']:
            fn=enc_fn(repo,path,line+1) or '?'
            same=[c for c in codes if any(r==repo and p==path for r,p,_ in c['nguon'])]
            near=[c for c in same if any(r==repo and p==path and abs(l-line)<=120 for r,p,l in c['nguon'])]
            byname=[c for c in codes if fn!='?' and re.search(r'\bfn\s+'+re.escape(fn)+r'\b|\b'+re.escape(fn)+r'\s*\(',c['than'])]
            st='CÓ mã trích cùng hàm' if near else ('có mã trích cùng tệp (xa >120 dòng)' if same else ('tên hàm xuất hiện trong khối khác' if byname else 'KHÔNG có mã trích'))
            if near: ok+=1
            print(f"ch{ch} {a['nhan']} -> {repo}:{path}:{line} ({fn}) : {st}")
print(na,'giả mã;',ok,'nguồn có mã trích cùng hàm')
print("== B. MÃ TRÍCH DÀI (>=18 dòng) KHÔNG có giả mã/lưu đồ cùng tệp trong chương")
nb=0
for ch,(algs,figs,codes) in R.items():
    tep={(r,p) for a in algs for r,p,_ in a['nguon']}|{(r,p) for g in figs for r,p,_ in g['nguon']}
    for c in codes:
        if c['sodong']>=18 and not any((r,p) in tep for r,p,_ in c['nguon']):
            r,p,l=c['nguon'][0]; nb+=1
            vl=len(re.findall(r'\b(for|while|loop)\b',c['than'])); nh=len(re.findall(r'\b(if|match|else)\b',c['than']))
            print(f"ch{ch}:{c['dong']} {r}:{p}:{l} ({enc_fn(r,p,l+1)}) {c['sodong']} dòng, vòng lặp {vl}, nhánh {nh}")
print(nb,'khối')
tot=sum(len(v[2]) for v in R.values()); print('tổng khối mã có nguồn:',tot,'; giả mã:',na,'; hình có nguondn/lưu đồ:',sum(len(v[1]) for v in R.values()))
print("== C. Lọc lại B: khối dài không có \\ref{alg:}/\\ref{fig:}/\\eqref trong 14 dòng trước và 10 dòng sau")
nc=0
for ch,(algs,figs,codes) in R.items():
    L=open(f'chapters/ch{ch}/main.tex',encoding='utf8').read().split('\n')
    tep={(r,p) for a in algs for r,p,_ in a['nguon']}|{(r,p) for g in figs for r,p,_ in g['nguon']}
    for c in codes:
        if c['sodong']<18 or any((r,p) in tep for r,p,_ in c['nguon']): continue
        i=c['dong']-1; j=i+c['sodong']+3
        ctx='\n'.join(L[max(0,i-14):i]+L[j:j+10])
        refs=re.findall(r'\\(?:eq)?ref\{((?:alg|fig|eq|tab):[^}]*)\}',ctx)
        vl=len(re.findall(r'\b(for|while|loop)\b',c['than'])); nh=len(re.findall(r'\b(if|match|else)\b',c['than']))
        r,p,l=c['nguon'][0]
        if not [x for x in refs if x.startswith(('alg:','fig:','eq:'))]:
            nc+=1; print(f"ch{ch}:{c['dong']} {p.split('/')[-1]}:{l} ({enc_fn(r,p,l+1)}) {c['sodong']}d vl{vl} nh{nh} | ref gần: {refs[:2]}")
print(nc,'khối')
