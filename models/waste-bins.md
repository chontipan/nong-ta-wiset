# waste-bins.onnx (opt-in, `?model=bins`)

4 classes: `plastic_bottle`, `recyclable`, `hazardous`, `general`. The app adds the bottle and
recyclable scores together for the recyclable bin and uses the bottle score only for the item name.
Input `pixel_values` [N,3,224,224] RGB scaled to 0..1, output `bin_probs` [N,4].

- Backbone: MobileNetV3-Large 1.0, ImageNet-21k then 1k (timm `mobilenetv3_large_100.miil_in21k_ft_in1k`,
  ONNX from `onnx-community`), Apache License 2.0. Weights stored as fp16, run in fp32.
- Head: softmax regression trained on 1,440 photos (360 per bin) from TrashNet (MIT), RealWaste (CC BY 4.0,
  Single et al., Information 2023, 14(12):633), AlphaTrash (MIT) and Garbage Classification 12 classes
  (Kaggle mostafaabla, ODbL). Training scripts: tools/train-waste-bins/.

Accuracy (2026-12-02, balanced over bins):

| Test | waste-bins, 4 bins | waste-bins, 3 app bins | RecycleNet Small, 3 app bins |
|---|---|---|---|
| 240 held-out photos from the same 4 datasets | 87.9% | 89.7% | 65.3% |
| AlphaTrash Thai photos, model trained without AlphaTrash | 54% | 63% (recyclable 94%, general 31%) | 49% (recyclable 97%, general 0%) |

Hazardous is learned from battery photos only (no bulbs, sprays or phones). Expect lower accuracy on the
kiosk camera until kiosk photos are added to training.
