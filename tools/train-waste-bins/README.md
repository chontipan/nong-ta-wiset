# Training the 4-bin model (models/waste-bins.onnx)

Scripts used on 2026-12-02 to build the public dataset and train the opt-in bin model.
Paths inside the scripts point at the working folders that were used (`/home/user/dl`,
`/home/user/build`, `/home/user/train`, `/home/user/clip`); change them before rerunning.

1. Download TrashNet (HF `garythung/trashnet`, dataset-resized.zip), RealWaste (HF parquet
   `shahzaibvohra/realwaste`), Garbage Classification 12 classes (HF mirror
   `UdaraChamidu/Garbage-Classification-with-12-classes`) and AlphaTrash (git clone
   `Patipol-BKK/alphatrash-dataset`).
2. `score_plastic.py` scores every "plastic" photo with CLIP ViT-B/32 (int8 ONNX from
   `Xenova/clip-vit-base-patch32`, loaded by `clipzs.py`): bottle or jug vs bag, cup, container, wrapper.
3. `build_dataset.py` maps source labels to the 4 bins, drops near-duplicates (perceptual hash),
   samples sources evenly and writes 300 train + 60 test photos per bin, padded to 320×320.
4. `feats.py` / `feats2.py mnv3l` extract features (flip augmented), `head.py` trains a softmax head,
   `export.py <out.onnx>` attaches the head to MobileNetV3-Large (`onnx-community/mobilenetv3_large_100.miil_in21k_ft_in1k`,
   Apache-2.0) and stores weights as fp16. `TRAIN_ONLY=1` trains on the train split only (for evaluation);
   the shipped model uses all 1,440 photos.

Needs: `pip install onnx onnxruntime pillow imagehash pyarrow tokenizers numpy`.
The int8 version of the backbone is not used: dynamic quantization dropped held-out accuracy from 88% to 55%.
