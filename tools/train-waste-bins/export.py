import sys; sys.path.insert(0,'/home/user/train')
import onnx, numpy as np
from onnx import helper, numpy_helper, TensorProto
from head import train, d
F=np.load('/home/user/train/f_mnv3l.npz')
import os
k=(d['split']=='train') if os.environ.get('TRAIN_ONLY') else np.ones(len(d['y']),bool)
X=np.concatenate([F['x'][k],F['xf'][k]]); y=np.concatenate([d['y'][k]]*2)
W,b=train(X,y,0.03)
m=onnx.load('/home/user/clip/mnv3l.onnx'); g=m.graph
feat='/flatten/Flatten_output_0'
# drop old classifier
old=[n for n in g.node if n.output[0]=='logits'][0]; g.node.remove(old)
used={i for n in g.node for i in n.input}
for init in list(g.initializer):
    if init.name not in used: g.initializer.remove(init)
g.initializer.extend([numpy_helper.from_array(W.T.astype(np.float32),'bin_head.weight'),numpy_helper.from_array(b.astype(np.float32),'bin_head.bias')])
g.node.extend([helper.make_node('Gemm',[feat,'bin_head.weight','bin_head.bias'],['bin_logits'],transB=1),
               helper.make_node('Softmax',['bin_logits'],['bin_probs'],axis=1)])
del g.output[:]
g.output.append(helper.make_tensor_value_info('bin_probs',TensorProto.FLOAT,['batch_size',4]))
# store large weights as fp16, cast back to fp32 at load
new_nodes=[]
for init in list(g.initializer):
    if init.data_type==TensorProto.FLOAT and np.prod(init.dims)>=1024:
        a=numpy_helper.to_array(init); g.initializer.remove(init)
        g.initializer.append(numpy_helper.from_array(a.astype(np.float16),init.name+'_fp16'))
        new_nodes.append(helper.make_node('Cast',[init.name+'_fp16'],[init.name],to=TensorProto.FLOAT))
nodes=new_nodes+list(g.node); del g.node[:]; g.node.extend(nodes)
m.metadata_props.append(onnx.StringStringEntryProto(key='labels',value='plastic_bottle,recyclable,hazardous,general'))
onnx.checker.check_model(m)
onnx.save(m,sys.argv[1])
