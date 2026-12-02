import numpy as np
d=np.load('/home/user/train/feats.npz')
CL=['plastic_bottle','recyclable','hazardous','general']
def train(X,y,l2=1e-3,epochs=400,lr=0.5,seed=0):
    mu=X.mean(0); sd=X.std(0)+1e-6; Z=(X-mu)/sd
    rng=np.random.default_rng(seed); W=rng.normal(0,0.01,(Z.shape[1],4)); b=np.zeros(4)
    Y=np.eye(4)[y]; cw=len(y)/(4*np.bincount(y,minlength=4)); sw=cw[y][:,None]
    for e in range(epochs):
        L=Z@W+b; L-=L.max(1,keepdims=True); P=np.exp(L); P/=P.sum(1,keepdims=True)
        G=(P-Y)*sw/len(y); W-=lr*(Z.T@G+l2*W); b-=lr*G.sum(0)
    # fold standardization into weights
    Wf=W/sd[:,None]; bf=b-mu@Wf
    return Wf,bf
def pred(X,W,b): L=X@W+b; L-=L.max(1,keepdims=True); P=np.exp(L); return P/P.sum(1,keepdims=True)
def bal(y,p,classes=range(4)):
    acc=[(p[y==c]==c).mean() for c in classes if (y==c).any()]; return np.mean(acc),acc
def conf(y,p): 
    M=np.zeros((4,4),int)
    for a,b_ in zip(y,p): M[a,b_]+=1
    return M
if __name__=='__main__':
    for feat in ['h18','view']:
        for l2 in [1e-4,1e-3,1e-2,3e-2]:
            tr=d['split']=='train'; te=~tr
            X=np.concatenate([d[feat][tr],d[feat+'f'][tr]]); y=np.concatenate([d['y'][tr]]*2)
            W,b=train(X,y,l2); p=pred(d[feat][te],W,b).argmax(1); a,_=bal(d['y'][te],p)
            at=d['src']=='alphatrash'
            X2=np.concatenate([d[feat][~at],d[feat+'f'][~at]]); y2=np.concatenate([d['y'][~at]]*2)
            W2,b2=train(X2,y2,l2); p2=pred(d[feat][at],W2,b2).argmax(1); a2,acc2=bal(d['y'][at],p2,[0,1,3])
            print(feat,l2,'test bal %.3f'%a,'| alphatrash-held-out bal %.3f'%a2,[round(x,2) for x in acc2])
