# BhoomiAI

Soil analysis and crop and fertilizer advice for farmers. Take a soil photo, enter six lab readings
(N, P, K, pH, organic matter, moisture), and get a health score, plain-language actions, crop and fertilizer
suggestions, a PDF report and a read-aloud version in English, Hindi or Kannada.

Built for the Infosys Springboard internship.

## What it does

| Feature | How |
|---|---|
| Soil health score and advice | Rule-based, using Soil Health Card ranges (`server/api/app/services/soil_analysis.py`) |
| Soil type from a photo | EfficientNet-B0 CNN, with a colour and texture random forest as fallback when torch is missing |
| Crop and fertilizer suggestions | Random forest models, merged with the photo's soil type |
| Safety check | If an ML fertilizer suggestion contradicts the rule ratings (for example DAP when phosphorus is High), the app shows a warning. The rules win |
| History | Save an analysis to see it later as a card with the photo and values |
| Report | PDF download (English) |
| Languages | English, Hindi, Kannada for screens, advice and read-aloud |
| Installable | PWA: Install button, offline notice page |

Nothing is saved until you press **Save**. Analyze is stateless.

## Project layout

```
client/web     Next.js 16 (App Router, JavaScript) frontend and PWA
server/api     FastAPI backend, MySQL database `bhoomiai`
ml             Data preparation, training scripts, prediction package (see ml/README.md)
```

## Run it locally (Windows PowerShell)

```powershell
# 1. Backend
cd server\api
python -m venv .venv ; .venv\Scripts\activate
pip install -r requirements.txt
# create server\api\.env with DATABASE_URL, JWT_SECRET (32+ chars), CORS_ORIGINS
uvicorn app.main:app --reload

# 2. Frontend (second terminal)
cd client\web
npm install
# create client\web\.env.local with NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Optional, for the CNN photo model: `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`
inside the backend venv. Without it, the app uses the baseline photo model.

Generate a secret: `python -c "import secrets; print(secrets.token_urlsafe(48))"`

### Environment variables

| Name | Where | Meaning |
|---|---|---|
| `DATABASE_URL` | backend | `mysql+pymysql://user:password@localhost:3306/bhoomiai` |
| `JWT_SECRET` | backend | Random string, 32+ characters. The server refuses to start without it |
| `CORS_ORIGINS` | backend | Comma-separated frontend addresses, e.g. `http://localhost:3000,https://your-app.vercel.app` |
| `UPLOAD_DIR`, `MAX_UPLOAD_MB` | backend | Where photos go, and the size limit (default 8 MB) |
| `ML_DIR` | backend | Path to the `ml` folder if it is not at the project root |
| `NEXT_PUBLIC_API_URL` | frontend | Backend address. Baked in at build time, so rebuild after changing it |

## Tests

```powershell
cd server\api
pip install pytest
python -m pytest -q tests
```
These cover the rating thresholds, score, pH bands and the ML-versus-rules consistency check (28 tests, no
database needed).

## Model results and limits

Read this before showing the numbers to anyone.

| Model | Data | Held-out result | What it means |
|---|---|---|---|
| Soil type from photo (CNN) | 7 classes, about 1,190 photos (Alluvial 52, Arid 284, Black 255, Laterite 219, Mountain 201, Red 109, Yellow 69) | accuracy **0.883** (colour/texture baseline 0.820) | Real, but classes are uneven and Alluvial and Yellow have few photos. Phone photos in different light will do worse |
| Crop (random forest) | Public crop dataset, N, P, K, pH only | accuracy **0.757**, **0.625** with 10% noise added to inputs | Public data is easy to separate and partly synthetic, so this does not prove field accuracy |
| Fertilizer (random forest) | 99 rows | 1.000 | **Not trustworthy.** Too few rows. The app cross-checks it against the rules |
| Dose model | AgriNet | skipped | Not enough reliable data |

Known limits:
* No public dataset pairs a soil photo with its lab values, so the two are merged at prediction time, not learned together.
* The soil-to-crop suitability table (`ml/bhoomi_ml/fusion.py`) comes from general agronomy and **needs an agronomist's confirmation**. Arid, mountain and yellow soils are not in it yet.
* Rating cut-offs follow common Soil Health Card ranges. Some states use their own.
* Guidance only. It does not replace a local agriculture officer or a lab recommendation.
* The PDF is English only. Hindi and Kannada appear on screen and in read-aloud.
* Read-aloud uses the browser's voices. Hindi and Kannada need a voice installed on the device (Edge and Android usually have them).

## Retraining

```powershell
cd ml
python -m venv .venv ; .venv\Scripts\activate
pip install -r requirements-ml.txt
python scripts\smoke_test.py            # must print SMOKE TEST PASSED
python scripts\prepare_data.py
python scripts\train_crop.py
python scripts\train_fertilizer.py
python scripts\prepare_images.py
python scripts\train_soil_baseline.py
python scripts\train_soil_cnn.py --epochs 15    # needs torch
```
Datasets, licences and unit caveats are in `ml/README.md`. Trained models and raw data are not in git
(`ml/models`, `ml/data` stay empty); copy them in or retrain.

## Deploying

* **Frontend**: Vercel, root directory `client/web`, environment variable `NEXT_PUBLIC_API_URL`.
* **Backend**: needs a public HTTPS address and the `ml/models` files. For a demo, run it on your laptop and expose it with a
  Cloudflare tunnel; for a permanent site use a VPS with Docker. Free tiers are too small for torch.
* Add the Vercel address to `CORS_ORIGINS`, and use a strong `JWT_SECRET`.
