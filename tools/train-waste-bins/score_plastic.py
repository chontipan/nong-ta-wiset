import sys,glob,json; sys.path.insert(0,'/home/user/build')
import clipzs,numpy as np
from PIL import Image
P=['a photo of a plastic drink bottle','a photo of a plastic bag','a photo of a plastic cup','a photo of a plastic food container','a photo of a plastic snack wrapper','a photo of a plastic jug or detergent bottle']
T=clipzs.embed_text(P)
fs=glob.glob('/home/user/dl/trashnet/dataset-resized/plastic/*.jpg')+glob.glob('/home/user/dl/g12/garbage_classification/plastic/*')+glob.glob('/home/user/dl/realwaste/img/Plastic_*')+glob.glob('/home/user/dl/alphatrash/repo/trash_dataset/*/plastic/*')
out={}
for i in range(0,len(fs),32):
    b=fs[i:i+32]; E=clipzs.embed_images([Image.open(f) for f in b]); pr=np.exp(100*E@T.T); pr/=pr.sum(1,keepdims=True)
    for f,p in zip(b,pr): out[f]=float(p[0]+p[5])
json.dump(out,open('/home/user/build/plastic_scores.json','w'))
print(len(out))
