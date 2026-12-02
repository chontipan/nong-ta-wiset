import glob, json, random, csv, os, collections, shutil
from PIL import Image, ImageOps
import imagehash, numpy as np
random.seed(2569)
DL='/home/user/dl'; OUT='/home/user/build/out/ta-wiset-dataset'
N_TRAIN, N_TEST = 300, 60
LIC={'trashnet':'MIT','realwaste':'CC BY 4.0','g12':'ODbL 1.0 (Kaggle page; images web-scraped)','alphatrash':'MIT'}
score=json.load(open('/home/user/build/plastic_scores.json'))
groups=collections.defaultdict(list)   # (class, source, label) -> files
def add(cls,src,lab,files):
    groups[(cls,src,lab)] += [f for f in files if 'Copy' not in os.path.basename(f)]
TN=DL+'/trashnet/dataset-resized/'; G=DL+'/g12/garbage_classification/'; RW=DL+'/realwaste/img/'; AT=DL+'/alphatrash/repo/trash_dataset/*/'
def g(p): return sorted(glob.glob(p))
for src,files in [('trashnet',g(TN+'plastic/*')),('g12',g(G+'plastic/*')),('realwaste',g(RW+'Plastic_*')),('alphatrash',g(AT+'plastic/*'))]:
    add('plastic_bottle',src,'plastic (CLIP: bottle)',[f for f in files if score[f]>=0.7])
    add('recyclable',src,'plastic (CLIP: not bottle)',[f for f in files if score[f]<=0.25])
for l in ['cardboard','paper','metal','glass']: add('recyclable','trashnet',l,g(TN+l+'/*'))
for l in ['cardboard','paper','metal','brown-glass','green-glass','white-glass']: add('recyclable','g12',l,g(G+l+'/*'))
for l in ['Cardboard','Paper','Metal','Glass']: add('recyclable','realwaste',l,g(RW+l+'_*'))
for l in ['paper','metal']: add('recyclable','alphatrash',l,g(AT+l+'/*'))
add('hazardous','g12','battery',g(G+'battery/*'))
add('general','trashnet','trash',g(TN+'trash/*'))
for l in ['trash','biological']: add('general','g12',l,g(G+l+'/*'))
for l in ['Miscellaneous Trash','Food Organics','Vegetation']: add('general','realwaste',l,g(RW+l+'_*'))
for l in ['general','organic']: add('general','alphatrash',l,g(AT+l+'/*'))

seen=[]  # global perceptual-hash dedup
def load(f):
    im=ImageOps.exif_transpose(Image.open(f)).convert('RGB'); return im
def dup(h):
    for s in seen:
        if h-s<=4: return True
    return False
def square(im,size=320):
    w,h=im.size; a=np.asarray(im)
    border=np.concatenate([a[0],a[-1],a[:,0],a[:,-1]]); col=tuple(int(x) for x in np.median(border,0))
    s=max(w,h); c=Image.new('RGB',(s,s),col); c.paste(im,((s-w)//2,(s-h)//2)); return c.resize((size,size),Image.LANCZOS)
if os.path.exists(OUT): shutil.rmtree(OUT)
rows=[]; summary={}
for cls in ['plastic_bottle','recyclable','hazardous','general']:
    keys=[k for k in groups if k[0]==cls]
    pools={k:random.sample(groups[k],len(groups[k])) for k in keys}
    picked=[]; need=N_TRAIN+N_TEST
    while len(picked)<need and any(pools.values()):
        for k in keys:
            while pools[k]:
                f=pools[k].pop()
                try: im=load(f)
                except Exception: continue
                h=imagehash.phash(im)
                if dup(h): continue
                seen.append(h); picked.append((k,f,im)); break
            if len(picked)>=need: break
    random.shuffle(picked)
    for i,(k,f,im) in enumerate(picked):
        split='train' if i<N_TRAIN else 'test'
        d=f'{OUT}/{split}/{cls}'; os.makedirs(d,exist_ok=True)
        name=f'{cls}_{k[1]}_{i:04d}.jpg'; square(im).save(f'{d}/{name}',quality=90)
        rows.append([split,cls,name,k[1],k[2],LIC[k[1]],f.replace(DL+'/','')])
    summary[cls]={'available':{f'{k[1]}:{k[2]}':len(groups[k]) for k in keys},
                  'picked':collections.Counter(f'{k[1]}:{k[2]}' for k,_,_ in picked)}
with open(f'{OUT}/manifest.csv','w',newline='',encoding='utf-8') as fh:
    w=csv.writer(fh); w.writerow(['split','class','file','source','source_label','license','original_path']); w.writerows(rows)
json.dump(summary,open('/home/user/build/summary.json','w'),indent=1,ensure_ascii=False)
print(json.dumps(summary,indent=1,ensure_ascii=False))
