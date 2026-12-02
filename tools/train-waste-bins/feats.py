import onnx, onnxruntime as ort, numpy as np, glob, os, sys
from PIL import Image
M='/home/user/nong-ta-wiset/models/recyclenet-small.onnx'
m=onnx.load(M)
for name in ['hardswish_18','view']:
    vi=onnx.helper.make_tensor_value_info(name,onnx.TensorProto.FLOAT,None); m.graph.output.append(vi)
so=ort.SessionOptions(); so.intra_op_num_threads=4
s=ort.InferenceSession(m.SerializeToString(),so)
MEAN=np.array([0.485,0.456,0.406],np.float32); STD=np.array([0.229,0.224,0.225],np.float32)
def prep(f,flip=False):
    im=Image.open(f).convert('RGB').resize((224,224),Image.BILINEAR)
    if flip: im=im.transpose(Image.FLIP_LEFT_RIGHT)
    return ((np.asarray(im,np.float32)/255-MEAN)/STD).transpose(2,0,1)
root='/home/user/build/out/ta-wiset-dataset'
CL=['plastic_bottle','recyclable','hazardous','general']
recs=[]
for split in ['train','test']:
    for ci,c in enumerate(CL):
        for f in sorted(glob.glob(f'{root}/{split}/{c}/*.jpg')): recs.append((split,ci,f,f.split('/')[-1].split('_')[-2]))
out={'h18':[],'view':[],'h18f':[],'viewf':[],'logits':[]}
for i in range(0,len(recs),32):
    b=recs[i:i+32]
    for flip in [False,True]:
        r=s.run(['hardswish_18','view','logits'],{'image':np.stack([prep(x[2],flip) for x in b])})
        if flip: out['h18f'].append(r[0]); out['viewf'].append(r[1])
        else: out['h18'].append(r[0]); out['view'].append(r[1]); out['logits'].append(r[2])
np.savez('/home/user/train/feats.npz',**{k:np.concatenate(v) for k,v in out.items()},split=np.array([r[0] for r in recs]),y=np.array([r[1] for r in recs]),src=np.array([r[3] for r in recs]),files=np.array([r[2] for r in recs]))
print(len(recs))
