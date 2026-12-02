import numpy as np, onnxruntime as ort
from tokenizers import Tokenizer
from PIL import Image, ImageOps
D='/home/user/clip/'
so=ort.SessionOptions(); so.intra_op_num_threads=4
vis=ort.InferenceSession(D+'vision_model_quantized.onnx',so)
txt=ort.InferenceSession(D+'text_model_quantized.onnx',so)
tok=Tokenizer.from_file(D+'tokenizer.json')
MEAN=np.array([0.48145466,0.4578275,0.40821073],np.float32); STD=np.array([0.26862954,0.26130258,0.27577711],np.float32)
def prep(img):
    img=ImageOps.exif_transpose(img).convert('RGB'); w,h=img.size; s=224/min(w,h)
    img=img.resize((max(224,round(w*s)),max(224,round(h*s))),Image.BICUBIC); w,h=img.size
    l=(w-224)//2;t=(h-224)//2; img=img.crop((l,t,l+224,t+224))
    a=(np.asarray(img,np.float32)/255-MEAN)/STD; return a.transpose(2,0,1)
def embed_text(prompts):
    enc=[tok.encode(p).ids for p in prompts]; L=max(map(len,enc))
    ids=np.array([e+[49407]*(L-len(e)) for e in enc],np.int64)
    names=[i.name for i in txt.get_inputs()]
    feed={'input_ids':ids}
    if 'attention_mask' in names: feed['attention_mask']=np.array([[1]*len(e)+[0]*(L-len(e)) for e in enc],np.int64)
    out=txt.run(None,feed); o=[x for x,n in zip(out,[o.name for o in txt.get_outputs()]) if n=='text_embeds'][0]
    return o/np.linalg.norm(o,axis=1,keepdims=True)
def embed_images(imgs):
    x=np.stack([prep(i) for i in imgs]); out=vis.run(None,{'pixel_values':x})
    o=[x for x,n in zip(out,[o.name for o in vis.get_outputs()]) if n=='image_embeds'][0]
    return o/np.linalg.norm(o,axis=1,keepdims=True)
