"""Waste3Bin-v2 hazardous gate on RealWaste (never used to train Waste3Bin-v2; no hazardous items) and battery recall sweep."""
import sys, numpy as np, onnxruntime as ort
from pathlib import Path
from PIL import Image
M = sys.argv[1]; RW = Path(sys.argv[2]); HZ = Path(sys.argv[3])
MEAN = np.array([0.485, 0.456, 0.406], np.float32).reshape(1, 3, 1, 1); STD = np.array([0.229, 0.224, 0.225], np.float32).reshape(1, 3, 1, 1)
s = ort.InferenceSession(M, providers=["CPUExecutionProvider"])
def run(paths):
    out = []
    for p in paths:
        x = np.transpose(np.asarray(Image.open(p).convert("RGB").resize((224, 224), Image.BICUBIC), np.float32) / 255.0, (2, 0, 1))[None]
        z = s.run(["logits"], {"image": (x - MEAN) / STD})[0][0]; e = np.exp(z - z.max()); out.append(e / e.sum())
    return np.array(out)
rw = sorted(p for p in RW.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
hz = sorted(p for p in HZ.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
pr, ph = run(rw), run(hz)
def stats(P, ts, tm):
    o = np.argsort(-P, 1); top = o[:, 0]; sc = P[np.arange(len(P)), top]; mg = sc - P[np.arange(len(P)), o[:, 1]]
    return (top == 2) & (sc >= ts) & (mg >= tm)
print(f"RealWaste n={len(rw)} (no hazardous) | batteries n={len(hz)}")
for ts, tm in [(0, 0), (0.80, 0.30), (0.85, 0.40), (0.88, 0.45), (0.90, 0.50), (0.95, 0.60)]:
    fa = stats(pr, ts, tm); rc = stats(ph, ts, tm)
    print(f"score>={ts:.2f} margin>={tm:.2f}: RealWaste false hazardous {fa.mean()*100:.2f}% ({fa.sum()}) | battery recall {rc.mean()*100:.1f}%")
