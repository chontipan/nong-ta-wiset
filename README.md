# EcoScan AI - น้องตาวิเศษ: แพลตฟอร์มขยะฮอมบุญ ♻️🇹🇭

เว็บแอปพลิเคชันคัดแยกขยะชุมชนอัจฉริยะ ประมวลผลภาพจากกล้องบนเบราว์เซอร์แบบออฟไลน์ (PWA / Privacy-First) ด้วย ONNX Runtime Web (WebAssembly) ตามมาตรฐาน 3 ถังของประเทศไทย (**เหลือง = รีไซเคิล**, **น้ำเงิน = ทั่วไป**, **แดง = อันตราย**)

🌐 **Live Production (`v49`)**: [https://nongtawiset.web.app](https://nongtawiset.web.app) · **Kiosk CLIP Mode**: [https://nongtawiset.web.app/?model=clip](https://nongtawiset.web.app/?model=clip)

---

## จุดเด่นและสถาปัตยกรรม Hybrid AI

วางขยะชิ้นเดียวกลางกรอบแล้วกดสแกน ผู้ใช้ยืนยันหนึ่งในสามถังก่อนบันทึก (ทั่วไป / รีไซเคิล / อันตราย) ขวดพลาสติกและขวดแก้วใช้ถังรีไซเคิลร่วมกัน ภาพจากกล้องประมวลผลในอุปกรณ์ 100% ส่งเฉพาะผลสแกนและสถิติรายวันขึ้น Firestore

- **โหมดมาตรฐาน (Default — `Waste3Bin-v2` เป็นตัวหลัก + `RecycleNet` ช่วยแยกชนิดวัสดุ & เตือนภัย, ~12.5 MB):**
  - **[`models/waste-3bin.onnx`](models/waste-3bin.onnx)** (`6.09 MB`, MobileNetV3-Small v2 — **ตัวตัดสินใจหลัก 3 ถัง**): เทรนจาก 4 แหล่งข้อมูลสมดุล 2,730 ภาพ (`AlphaTrash` ไทย + `NawanolT` ไทย + `TrashNet` + `HuggingFace` ขยะอันตราย/พื้นหลังจริง พร้อม GaussianBlur & RandomErasing) ทดสอบข้ามชุดข้อมูลที่ไม่เคยเห็นได้เฉลี่ย **90.65%** (`AlphaTrash test` `85.00%`, `NawanolT test` `92.50%`, `HF Diverse` `94.44%`), **ขยะอันตราย `F1 97.84%` (Recall `99.45%`)**, ประมวลผล **~2.5 ms/ภาพ** (เหนือกว่า `CLIP 8-bit Zero-Shot` ที่ `78.88%` และ `RecycleNet` ที่ `53.34%` บนชุดทดสอบเดียวกัน)
  - **[`models/recyclenet-small.onnx`](models/recyclenet-small.onnx)** (`6.40 MB`, MobileNetV3-Small — **ตัวช่วยความปลอดภัย & แยกวัสดุย่อย**): ทำหน้าที่ตรวจเตือน **ถ่าน/แบตเตอรี่**, **เหรียญ**, **โฟม**, ระบุชื่อวัสดุรีไซเคิลย่อย (ขวดพลาสติก/ขวดแก้ว/กระป๋อง/กระดาษ) เมื่อเห็นพ้องกับ `Waste3Bin-v2`, และเป็นโมเดลสำรอง
- **โหมดตู้ชุมชน Kiosk (Opt-in `CLIP ViT-B/32 8-bit ONNX` — เปิดผ่านปุ่ม `🧠 โมเดล AI` หรือ `?model=clip`):**
  - ใช้ **[`models/clip-text-embeddings.json`](models/clip-text-embeddings.json)** (`36.0 KB`, 8 คลาส รวมคลาส `background`) และโหลดโมเดลภาพ `vision_model_quantized.onnx` (`~89 MB`) มาแคชถาวรใน Cache API (`ecoscan-clip-v1`) สำหรับทำงานออฟไลน์ระยะยาว ทนต่อแสงและฉากหลังใหม่ตั้งแต่วันแรก
- **โฟกัสกลางจอ 72% + กันกล้องกระพริบ + ตัดฉากหลังว่าง (Empty-Frame Gate):**
  - โมเดลทุกรุ่นครอปเฉพาะ **พื้นที่กลางกรอบ `72%`** (`CENTER_FOCUS_RATIO = 0.72`) ตัดพื้นหลังรกรุงรังรอบขอบภาพ, เปิดล็อก `focusMode`/`exposureMode`/`whiteBalanceMode` ต่อเนื่องระดับฮาร์ดแวร์, รอบตรวจจับไวขึ้น (`160 ms`) พร้อม **Anti-Flicker Hysteresis** (ไม่รีเซ็ตกรอบเมื่อเบลอ 1–2 เฟรม) และ **Empty-Frame Gate** (`70% ROI` diff < `9.5%`) พร้อมวัดความเร็ว **`ms/ภาพ`** สดใน **`📊 รายงานสรุป`**
- **ความปลอดภัยขยะอันตราย & บริบทชุมชน:**
  - ตัวตรวจถ่าน/ถ่านกระดุม + [`battery-ocr.js`](battery-ocr.js) (Tesseract.js อ่านรหัสถ่าน เช่น `CR2032`, `CR2025`) เตือนให้ผู้ใช้ตรวจสอบก่อนทิ้งเสมอ, รองรับเสียงพูด **ภาษากลาง** และ **คำเมืองล้านนา**, และกระดานราคารับซื้อจาก [`prices.json`](prices.json) / Firestore

[ONNX Runtime Web](https://onnxruntime.ai/docs/tutorials/web/) · [RecycleNet Backbone](https://huggingface.co/LeoYan/recyclenet-mobilenetv3) · [CLIP ViT-B/32 8-bit ONNX](https://huggingface.co/Xenova/clip-vit-base-patch32)

---

## โครงสร้างระบบ

```mermaid
flowchart LR
    Camera["กล้องโหมดปกติหรือ Kiosk"] --> BgGate["Empty-Frame Gate (ROI 70%, diff >= 9.5%)"]
    BgGate --> Mode{"เลือกโหมด AI"}
    Mode -- "มาตรฐาน (Default)" --> Dual["Waste3Bin-v2 หลัก (6.1 MB) + RecycleNet เสริม (6.4 MB)"]
    Mode -- "Kiosk (?model=clip)" --> Clip["CLIP ViT-B/32 8-bit ONNX (~89 MB, Cached)"]
    Mode -- "Custom URL / ./model/" --> TM["Teachable Machine (TF.js)"]
    Dual --> Choice["แนะนำถัง 3 สี + เตือนถ่าน/OCR + วัด ms/ภาพ"]
    Clip --> Choice
    TM --> Choice
    Choice --> Local["ประวัติในเครื่อง (LocalStorage)"]
    Choice --> Firestore["Firestore: รายการสแกน & สถิติรายวัน"]
    Cache["Service Worker (v49) + Cache API"] --> Dual
```

| ส่วน | ไฟล์ที่เกี่ยวข้อง | หน้าที่ |
| --- | --- | --- |
| หน้าเว็บและโหมดตู้ | [`index.html`](index.html), [`styles.css`](styles.css), [`app.js`](app.js) | เปิดกล้อง, Empty-Frame Gate, สลับโหมด AI, แสดงผล 3 ถังสี, วัดความเร็ว `ms/ภาพ`, ยืนยันผลก่อนบันทึก |
| การประมวลผลภาพ | [`ai-vision.js`](ai-vision.js), [`models/recyclenet-small.onnx`](models/recyclenet-small.onnx), [`models/waste-3bin.onnx`](models/waste-3bin.onnx), [`models/clip-text-embeddings.json`](models/clip-text-embeddings.json), [`vendor/ort/`](vendor/ort/) | ครอปโฟกัส `72%` และรัน RecycleNet, Thai 3-Bin ONNX, CLIP 8-bit ONNX, และ Teachable Machine ในเบราว์เซอร์ |
| ตรวจรหัสถ่าน (OCR) | [`battery-ocr.js`](battery-ocr.js), [`vendor/ocr/`](vendor/ocr/) | อ่านรหัสถ่านกระดุม/แบตเตอรี่แบบออฟไลน์เพื่อลดการทิ้งขยะอันตรายปะปน |
| ออฟไลน์และแคช | [`sw.js`](sw.js), [`manifest.webmanifest`](manifest.webmanifest) | แคชแอปและโมเดล ONNX (`CACHE_VERSION = v49`) ให้ใช้งานได้แม้ไม่มีอินเทอร์เน็ต |
| ข้อมูลและสถิติ | [`app.js`](app.js), [`firestore.rules`](firestore.rules), [`prices.json`](prices.json) | บันทึกผลสแกนลง `scans` และสถิติรวม/แยกตู้ลง `stats` โดยประมวลผลภาพในเครื่องเท่านั้น |
| เว็บจริงและการตรวจสอบ | [`firebase.json`](firebase.json), [`.github/workflows/firebase-deploy.yml`](.github/workflows/firebase-deploy.yml), [`tests/`](tests/) | ทดสอบ Firestore rules + Playwright smoke tests บน GitHub Actions ก่อน deploy ขึ้น `nongtawiset.web.app` |

---

## 🚀 การติดตั้งและรันในเครื่อง (Local Setup)

```bash
# Clone repository
git clone https://github.com/chontipan/nong-ta-wiset.git
cd nong-ta-wiset

# รัน Local Server ด้วย Node.js
node server.js
```

เปิดเบราว์เซอร์ไปที่: `http://localhost:8080`

---

## 🏪 ตั้งค่าตู้ (Kiosk)

- **ตั้งชื่อตู้**: เปิดลิงก์ `https://nongtawiset.web.app/?kiosk=ตลาดแม่จัน` ครั้งเดียว เครื่องจะจำชื่อไว้ ทุกการสแกนจะบันทึกชื่อตู้ไปด้วย
- **เปิดโหมด CLIP 8-bit อัตโนมัติ**: เปิดลิงก์ `https://nongtawiset.web.app/?kiosk=ตลาดแม่จัน&model=clip` (หรือกด `🧠 โมเดล AI` → **เปิดใช้โหมดตู้ชุมชน (CLIP 8-bit)** และสามารถสลับกลับด้วย `?model=default`)
- **ตั้งค่าฉากหลังเปล่า**: เปิด `🧠 โมเดล AI` → กด **บันทึกฉากหลังเปล่าตอนนี้** เมื่อหน้าตู้ยังไม่มีขยะ
- **ตู้ดูแลตัวเอง**: กล้องหลุดเชื่อมต่อใหม่เอง, รีเฟรชหน้าตอนตี 3 เมื่อไม่มีคนใช้ (กลับเข้าโหมดตู้ให้เอง), โหลด AI ไม่ได้ลองใหม่ทุก 15 วินาที

---

## 🧪 การทดสอบ

```bash
npm install
npm run test:rules   # ทดสอบกฎ Firestore ด้วย emulator (ต้องมี Java)
npm run test:smoke   # เปิดหน้าเว็บจริงด้วยกล้องจำลอง ไม่เขียนข้อมูลลงฐานข้อมูลจริง
```

GitHub Actions รันทั้งสองชุดทุก PR และทุก push หากผ่านทั้งหมดจึง deploy ขึ้น `https://nongtawiset.web.app` อัตโนมัติ

---

## 📦 การ Deploy ขึ้น Firebase Hosting

```bash
# Deploy to Production (site: nongtawiset ใน project: waste-5b576)
npx -y firebase-tools deploy --only hosting --project waste-5b576
```
