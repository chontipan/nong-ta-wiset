import onnx, onnxruntime as ort, numpy as np, sys
from PIL import Image
name=sys.argv[1]
CFG={'mnv3l':('/home/user/clip/mnv3l.onnx','pixel_values','/flatten/Flatten_output_0',[0,0,0],[1,1,1]),
     'mnv3l8':('/home/user/clip/mnv3l_int8.onnx','pixel_values','/flatten/Flatten_output_0',[0,0,0],[1,1,1]),
     'mnv2':('/home/user/clip/mnv2.onnx','pixel_values','/mobilenet_v2/Flatten_output_0',[.5,.5,.5],[.5,.5,.5]),
     'clip':('/home/user/clip/vision_model_quantized.onnx','pixel_values','image_embeds',[0.48145466,0.4578275,0.40821073],[0.26862954,0.26130258,0.27577711])}
path,inp,feat,mean,std=CFG[name]
m=onnx.load(path)
if feat not in [o.name for o in m.graph.output]:
    m.graph.output.append(onnx.helper.make_tensor_value_info(feat,onnx.TensorProto.FLOAT,None))
so=ort.SessionOptions(); so.intra_op_num_threads=4
s=ort.InferenceSession(m.SerializeToString(),so)
MEAN=np.array(mean,np.float32); STD=np.array(std,np.float32)
d=np.load('/home/user/train/feats.npz')
def prep(f,flip):
    im=Image.open(f).convert('RGB').resize((224,224),Image.BILINEAR)
    if flip: im=im.transpose(Image.FLIP_LEFT_RIGHT)
    return ((np.asarray(im,np.float32)/255-MEAN)/STD).transpose(2,0,1)
fs=list(d['files']); A=[];B=[]
for i in range(0,len(fs),32):
    b=fs[i:i+32]
    A.append(s.run([feat],{inp:np.stack([prep(f,False) for f in b])})[0].reshape(len(b),-1))
    B.append(s.run([feat],{inp:np.stack([prep(f,True) for f in b])})[0].reshape(len(b),-1))
np.savez(f'/home/user/train/f_{name}.npz',x=np.concatenate(A),xf=np.concatenate(B))
