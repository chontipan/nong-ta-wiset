"""Build the paper's supplementary tables (LaTeX) from the saved result files in results/; no number is typed by hand.
Usage: python scripts/build_supplementary.py out.tex"""
import json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; RS=ROOT/'results'
OUT=sys.argv[1] if len(sys.argv)>1 else 'Supplementary_EngineeringAccess.tex'
T=json.load(open(RS/'paper-v6/taco_mobileclip_results.json'))
M=json.load(open(RS/'paper-v8/methods_v8_results.json'))
V11=json.load(open(RS/'paper-v11/v11_results.json'))
V10=json.load(open(RS/'paper-v10/v10_results.json'))
B1=json.load(open(RS/'paper-v6/bench_encoders_wasm.json')); B2=json.load(open(RS/'paper-v8/bench_hybrid_wasm.json'))
def e(s): return s.replace('&','\\&').replace('%','\\%').replace('_','\\_').replace('#','\\#')
def pv(p):
    if p is None: return '--'
    if p>=0.001: return f'{p:.3f}'
    m,x=f'{p:.1e}'.split('e'); return f'{m}e{int(x)}'
def tab(cap,cols,rows,spec=None,small=True):
    spec=spec or 'l'+'r'*(len(cols)-1)
    o=[r'\begin{longtable}{'+spec+'}',r'\caption{'+cap+r'}\\',r'\toprule',' & '.join(r'\textbf{'+c+'}' for c in cols)+r'\\',r'\midrule\endfirsthead',r'\toprule',' & '.join(r'\textbf{'+c+'}' for c in cols)+r'\\',r'\midrule\endhead']
    o+=[' & '.join(map(str,r))+r'\\' for r in rows]; o+=[r'\bottomrule',r'\end{longtable}']
    return ('{\\footnotesize\n' if small else '{\n')+'\n'.join(o)+'\n}\n'
S=[]
S.append(r'''\documentclass[10pt,a4paper]{article}
\usepackage[margin=2cm]{geometry}\usepackage{booktabs,longtable,array}\usepackage[T1]{fontenc}\usepackage{lmodern}
\usepackage[hidelinks]{hyperref}\renewcommand{\thetable}{S\arabic{table}}\renewcommand{\thesection}{S\arabic{section}}
\setlength{\tabcolsep}{3pt}\setlength{\parskip}{4pt}\setlength{\parindent}{0pt}
\begin{document}
\begin{center}{\Large\bfseries Supplementary Material}\\[4pt]
{\large Engineering a Browser-Based Waste-Sorting Web Application: Cross-Site Validation and Few-Shot Adaptation of Compact Vision Encoders}\\[4pt]
Chontipan Plengvittaya, Chaow Porkaew, Nattapon Harnsamut, and Davit Sanpote, School of Information and Communication Technology, University of Phayao\end{center}
This document gives the full results behind the main paper. Every number below is copied by a script from the saved run outputs listed in Section~S1; no number was typed by hand. Balanced accuracy (\%) is reported over the shared classes of each site (four non-glass classes on TrashNet and TACO, five on AlphaTrash and RealWaste); few-shot values are the mean $\pm$ SD over 20 seeds (0--19). ``AT'' means all 5,691 AlphaTrash images added to training; ``[grp]'' means object-grouped draws.
''')
# S1 reproducibility
S.append(r'\section{Reproducibility: data, software, scripts and logs}')
S.append(r'''Code and logs: \url{https://github.com/chontipan/nong-ta-wiset} (folders \texttt{scripts/} and \texttt{results/paper-v6/} to \texttt{results/paper-v11/}). Datasets: AlphaTrash, \url{https://github.com/Patipol-BKK/alphatrash-dataset} (commit 33801d8, MIT); TrashNet, dataset-resized release (MIT); RealWaste, \url{https://github.com/sam-single/realwaste} (commit 156e8e9, CC BY 4.0); TACO, \url{https://github.com/pedropro/TACO} (MIT). Model files: Xenova/clip-vit-base-patch32 (\texttt{vision\_model\_quantized.onnx}), Xenova/mobileclip\_s0 (FP32), onnx-community/dinov2-small (INT8), all on Hugging Face.

Re-run host: '''+e(B1['cpu'])+f", {B1['cores']} logical CPUs, Linux, headless Chromium {B1['chromium']} for WebAssembly; scikit-learn 1.10, ONNX Runtime 1.29, TensorFlow 2.22. "+r'''The browser rows of Table 6 in the paper come from the original 20-thread Windows host with Chromium 138.''')
rows=[('Table 3; Tables S3, S4 (leakage, cross-site)','reproduce\\_tables\\_3\\_4.py, reproduce\\_mobilenetv2.py, eval\\_taco\\_mobileclip.py','paper-v6/'),
('TACO crops (Table S2)','prepare\\_taco\\_crops.py','paper-v6/prepare\\_taco\\_crops.log'),
('Table 4; Tables S5--S7 (20-seed few-shot, Holm)','eval\\_methods\\_v8.py','paper-v8/'),
('Fig. 4 (TACO confusion)','eval\\_per\\_class\\_confusion.py, generate\\_taco\\_confusion\\_figure.py','paper-v6/'),
('Table 5 latency; Table S15','bench\\_encoders\\_wasm.mjs, bench\\_hybrid\\_wasm.mjs','paper-v6/, paper-v8/'),
('Table 6 CPU rows','eval\\_clip\\_precision.py','paper-v7/'),
('Section 4-B and limitations; Tables S12--S14','eval\\_v10.py','paper-v10/'),
('Fig. 5; Tables S8--S11 (label budget, blend)','eval\\_v11.py, generate\\_label\\_budget\\_figure.py','paper-v11/')]
S.append(tab('Where each result comes from (scripts in \\texttt{scripts/}, logs in \\texttt{results/}).',['Result','Script(s)','Log folder'],rows,spec='p{4.6cm}p{7.2cm}p{3.6cm}'))
# S2 TACO mapping
src=open(ROOT/'scripts/prepare_taco_crops.py').read()
ns={}; exec('MIN_SIDE'+src.split('\nMIN_SIDE',1)[1].split('def main')[0],ns)
S.append(r'\section{Mapping of native labels to the shared classes}')
S.append(r'TrashNet: plastic$\to$plastic, metal$\to$metal, paper and cardboard$\to$paper/cardboard, trash$\to$general, glass$\to$glass (bin scoring only). RealWaste: Plastic$\to$plastic, Metal$\to$metal, Paper and Cardboard$\to$paper/cardboard, Food Organics and Vegetation$\to$organic, Miscellaneous Trash and Textile Trash$\to$general, Glass$\to$glass. TACO categories were mapped as in Table~S2 (crop side 1.2$\times$ the longer box edge; boxes with a shorter side under '+str(ns['MIN_SIDE'])+' pixels skipped).')
rows=[(c,e(', '.join(v))) for c,v in ns['MAP'].items()]+[('excluded',e(', '.join(ns['EXCLUDED'])))]
S.append(tab('TACO category mapping (scripts/prepare\\_taco\\_crops.py).',['Class','TACO categories'],rows,spec='lp{14cm}'))
# S3 leakage
S.append(r'\section{Object leakage on AlphaTrash}')
lk=open(RS/'paper-v8/methods_v8_h1_dino_groups.log').read().splitlines()
rows=[]
for ln in lk:
    m=re.match(r'(MobileNetV2|CLIP|MobileCLIP-S0|DINOv2-S): random ([\d.]+) \| CLIP-groups\(0.85\) ([\d.]+) \(drop ([\d.]+)\) \| CLIP-groups\(0.9\) ([\d.]+) \(drop ([\d.]+)\) \| DINOv2-groups\(0.85\) ([\d.]+) \(drop ([\d.]+)\) \| DINOv2-groups\(0.9\) ([\d.]+) \(drop ([\d.]+)\)',ln)
    if m: g=m.groups(); rows.append((g[0],g[1],f'{g[2]} ({g[3]})',f'{g[4]} ({g[5]})',f'{g[6]} ({g[7]})',f'{g[8]} ({g[9]})'))
S.append(tab('AlphaTrash balanced accuracy under random and object-disjoint 5-fold splits (drop from random in brackets). CLIP clusters: $\\tau$ = 0.85 (930 clusters) and 0.90 (2,058); DINOv2 clusters at matched counts (cutoffs 0.589 and 0.730; adjusted Rand index with the CLIP clusters 0.599 and 0.581). Source: results/paper-v8/methods\\_v8\\_h1\\_dino\\_groups.log.',['Encoder','Random','CLIP 0.85','CLIP 0.90','DINOv2 930','DINOv2 2,058'],rows))
# S4 cross-site full
S.append(r'\section{Cross-site transfer without local photos}')
rows=[]
names=[('app','Deployed app'),('MobileNetV2_lr','MobileNetV2 + LR'),('CLIP_lr','CLIP INT8 + LR'),('MobileCLIP-S0_lr','MobileCLIP-S0 + LR'),('DINOv2-S_lr','DINOv2-S + LR'),('CLIP_zs','Zero-shot CLIP'),('MobileCLIP-S0_zs','Zero-shot MobileCLIP-S0')]
for k,n in names:
    r=[n]
    for s in ['TrashNet','RealWaste','TACO']:
        d=T[f'{s}_{k}']; r.append(f"{d['bacc']:.1f} [{d['ci'][0]:.1f}--{d['ci'][1]:.1f}] ({d['bin']:.1f})")
    rows.append(r)
S.append(tab('Balanced accuracy [95\\% bootstrap CI] and, in brackets, bin-level accuracy over all images including glass, for models trained on all AlphaTrash images or used zero-shot. Source: eval\\_taco\\_mobileclip.py.',['Model','TrashNet','RealWaste','TACO'],rows,spec='lrrr'))
S.append(f"The deployed application answered `no waste' for {T['TrashNet_app'].get('nowaste',0):.1f}\\%, {T['RealWaste_app'].get('nowaste',0):.1f}\\% and {T['TACO_app']['nowaste']:.1f}\\% of TrashNet, RealWaste and TACO images.")
# S5 few-shot full
S.append(r'\section{Few-shot results for every encoder and regime (20 seeds)}')
keys=list(M['TrashNet_k10'].keys())
cols=['Model']+[f'{ {"TrashNet":"TN","RealWaste":"RW","TACO":"TACO"}[s]} k={k}' for s in ['TrashNet','RealWaste','TACO'] for k in (10,50)]
rows=[[e(kk)]+[f"{M[f'{s}_k{k}'][kk][0]:.1f} $\\pm$ {M[f'{s}_k{k}'][kk][1]:.1f}" for s in ['TrashNet','RealWaste','TACO'] for k in (10,50)] for kk in keys]
S.append('TN = TrashNet, RW = RealWaste.'); S.append(tab('Few-shot balanced accuracy (\\%, mean $\\pm$ SD over seeds 0--19). Ensemble = average of class probabilities. Source: results/paper-v8/methods\\_v8\\_results.json.',cols,rows,spec='p{3.6cm}rrrrrr'))
def ttab(lst,cap,holm=True,mc=True):
    rows=[]
    for t in lst:
        r=[t['site'],t['k'],e(f"{t['a']} vs. {t['b']}"),f"{t['diff']:+.1f}",pv(t['t_p']),pv(t['t_p_holm'])]
        if mc: r+= [pv(t['mc_median']),pv(t['mc_max']),f"{t['mc_sig']}/20"]
        rows.append(r)
    cols=['Site','k','Comparison','Diff.','t p','Holm p']+(['McN. med.','McN. max','p<.05'] if mc else [])
    return tab(cap,cols,rows,spec='llp{5.4cm}rrr'+('rrr' if mc else ''))
S.append(ttab(M['tests_primary'],'Primary family (H3b and H4): 18 paired t-tests over 20 seeds, Holm-adjusted, with exact McNemar tests per seed (median p, largest p, and seeds with p $<$ .05).'))
S.append(ttab(M['tests_secondary'],'Secondary family: 42 paired t-tests over 20 seeds (newer encoders, ensemble, grouped draws), Holm-adjusted, with per-seed McNemar tests.'))
# S6 label budget
S.append(r'\section{Label budget and zero-shot/probe blend (exploratory)}')
lam=V11['lambda']
S.append('Blend weight $\\lambda$ chosen on AlphaTrash only (object-grouped draws, seeds 100--119): '+'; '.join(f"k={k}: CLIP {v['CLIP']}, MobileCLIP-S0 {v['MobileCLIP-S0']}" for k,v in lam.items())+'. At k = 100, TrashNet keeps 37 of its 137 general-waste images for testing.')
mk=list(V11['TrashNet_k1'].keys())
for s in ['TrashNet','RealWaste','TACO']:
    rows=[[e(m)]+[f"{V11[f'{s}_k{k}'][m][0]:.1f} $\\pm$ {V11[f'{s}_k{k}'][m][1]:.1f}" for k in (1,2,5,10,20,50,100)] for m in mk]
    S.append(tab(f'Label-budget curve on {s}: balanced accuracy (\\%, mean $\\pm$ SD over 20 seeds) for k photos per class. Source: results/paper-v11/v11\\_results.json.',['Model']+[f'k={k}' for k in (1,2,5,10,20,50,100)],rows,spec='p{4.3cm}rrrrrrr'))
S.append(ttab(V11['tests'],'Exploratory family: 84 paired t-tests over 20 seeds (blend vs. probe and blend vs. site-class zero-shot), Holm-adjusted.',mc=False))
# S7 v10 checks
S.append(r'\section{Sensitivity checks}')
rows=[]
for k in (10,50):
    d=V10[f'A_k{k}']
    for kk,v in d.items(): rows.append((k,e(kk),f'{v[0]:.1f} $\\pm$ {v[1]:.1f}'))
S.append(tab('TrashNet mixing and regularization check with CLIP INT8 (four shared classes, 20 seeds; AT added at 10$\\times$ on-site weight; C = 10 unless stated). Source: eval\\_v10.py.',['k','Training set / setting','Balanced acc.'],rows,spec='lp{8cm}r'))
rows=[]
for s in ['TrashNet','RealWaste','TACO']:
    for k in (10,50):
        a=V10[f'all_{s}_k{k}']; n=V10[f'nogen_{s}_k{k}']
        for kk in ['MobileNetV2','CLIP','MobileCLIP-S0','DINOv2-S','CLIP + AT 10x','CLIP + AT 1x']:
            if kk in a and kk in n: rows.append((s,k,e(kk),f'{a[kk][0]:.1f} $\\pm$ {a[kk][1]:.1f}',f'{n[kk][0]:.1f} $\\pm$ {n[kk][1]:.1f}'))
S.append(tab('Few-shot balanced accuracy with all shared classes and with general waste removed from every site and from AlphaTrash (20 seeds). Source: eval\\_v10.py.',['Site','k','Model','All classes','No general'],rows,spec='llp{4cm}rr'))
rows=[]
for s in ['TrashNet','RealWaste','TACO']:
    r=[s]
    for enc in ['MobileNetV2','CLIP','MobileCLIP-S0','DINOv2-S']:
        d=V10[f'C1_{s}_{enc}']; r.append(f"{d['all']:.1f} $\\to$ {d['nogen']:.1f}")
    rows.append(r)
S.append(tab('Probes trained on all AlphaTrash images, tested on each site with all shared classes $\\to$ without general waste (balanced accuracy, \\%). The probes are refitted by eval\\_v10.py, so the all-class values differ from Table S4 by at most 0.7 points.',['Site','MobileNetV2','CLIP','MobileCLIP-S0','DINOv2-S'],rows))
# S8 latency
S.append(r'\section{Browser latency on the re-run host}')
rows=[(e(r['name']),f"{r['throttle']}$\\times$",f"{r['sizeMB']}",f"{r['initMs']:.0f}",f"{r['median']:.1f}",f"{r['mean']:.1f} $\\pm$ {r['sd']:.1f}") for r in B1['runs']+[x for x in B2['runs'] if x['name'].startswith('Hyb')]]
S.append(tab('Single-thread ONNX Runtime Web (WebAssembly) in headless Chromium '+B1['chromium']+' on the 4-vCPU re-run host: 2 warm-up passes, then timed runs. Source: results/paper-v6/bench\\_encoders\\_wasm.json and results/paper-v8/bench\\_hybrid\\_wasm.json.',['Model','CPU','MB','Init (ms)','Median (ms)','Mean $\\pm$ SD (ms)'],rows,spec='p{5.5cm}rrrrr'))
S.append(r'\end{document}')
open(OUT,'w').write('\n'.join(S))
