# BhoomiAI

**AI soil analysis and crop advice for farmers, from a phone photo and six lab readings.**

Live demo (frontend): https://bhoomi-ai-liart.vercel.app

## The problem

A Soil Health Card is a table of numbers. Most farmers cannot tell from it what is wrong with their soil, what to add, or
which crop suits it, and advice from an agriculture officer is not always within reach. Reports are also in English, and
farmers rarely track how a field changes from one season to the next.

## What BhoomiAI does

1. The farmer takes a **photo of the soil** and types the **six readings** from the lab report: nitrogen, phosphorus,
   potassium, pH, organic matter and moisture.
2. The app returns, in seconds:
   * a **soil health score** (0 to 100) with a rating for each reading (low, medium, high; pH band),
   * **plain-language actions**, most urgent first,
   * the **soil type** recognised from the photo,
   * **suggested crops** and **fertilizers**, with a warning when a suggestion conflicts with the ratings,
   * a **PDF report**, and a **read-aloud** version.
3. Everything is available in **English, Hindi and Kannada**.
4. The farmer can **save** the result. Saved tests appear on a **History** page as cards with the photo and values.
5. It installs on a phone like an app (PWA).

## Screenshots

### 1. Analyze: add a photo and six lab values
<table>
<tr><td align="center" width="33%"><img src="docs/screenshots/01-analyze-empty.png" width="240"><br><sub>Start: photo and lab values are required</sub></td><td align="center" width="33%"><img src="docs/screenshots/01b-lab-form-empty.png" width="240"><br><sub>Lab value fields, one per reading</sub></td><td align="center" width="33%"><img src="docs/screenshots/02-photo-added.png" width="240"><br><sub>Photo added from camera or gallery</sub></td></tr>
<tr><td align="center" width="33%"><img src="docs/screenshots/03-lab-values.png" width="240"><br><sub>Six readings filled in</sub></td><td></td><td></td></tr>
</table>

### 2. While it analyzes, and the result
<table>
<tr><td align="center" width="33%"><img src="docs/screenshots/04-analyzing.png" width="240"><br><sub>Animation and farming tips while waiting</sub></td><td align="center" width="33%"><img src="docs/screenshots/05-result-score.png" width="240"><br><sub>Soil health score and a rating for each reading</sub></td><td align="center" width="33%"><img src="docs/screenshots/06-recommendations.png" width="240"><br><sub>Soil type from the photo and best-suited crops</sub></td></tr>
</table>

### 3. Fertilizer advice with a safety check
<table>
<tr><td align="center" width="33%"><img src="docs/screenshots/07-fertilizer-warning.png" width="240"><br><sub>The app warns when an ML suggestion conflicts with the lab ratings</sub></td><td align="center" width="33%"><img src="docs/screenshots/13-pdf-report.png" width="240"><br><sub>Downloadable PDF report</sub></td><td align="center" width="33%"><img src="docs/screenshots/14-api-docs.png" width="240"><br><sub>Backend API (FastAPI docs)</sub></td></tr>
</table>

### 4. Hindi and Kannada
<table>
<tr><td align="center" width="33%"><img src="docs/screenshots/08-hindi-result.png" width="240"><br><sub>Hindi: ratings and what to do</sub></td><td align="center" width="33%"><img src="docs/screenshots/09-hindi-fertilizer.png" width="240"><br><sub>Hindi: fertilizer and warnings</sub></td><td align="center" width="33%"><img src="docs/screenshots/10-kannada.png" width="240"><br><sub>Kannada: recommendations</sub></td></tr>
</table>

### 5. History
<table>
<tr><td align="center" width="33%"><img src="docs/screenshots/11-history.png" width="240"><br><sub>Saved tests as cards with photo and values</sub></td><td align="center" width="33%"><img src="docs/screenshots/12-history-analysis.png" width="240"><br><sub>Open a saved test to see its full analysis</sub></td><td></td></tr>
</table>

## How it works

```
 soil photo ──► CNN (EfficientNet-B0) ──► soil type probabilities ─┐
                                                                   ├─► crop and fertilizer models ─► suggestions
 six lab values ─► rule-based Soil Health Card analysis ───────────┤
                         │                                         │
                         └─► score, ratings, actions ◄── consistency check (rules win over ML)
```

* The **rules** follow Soil Health Card ranges and drive the score and the advice. They are the source of truth.
* The **photo model** finds the soil type (Alluvial, Arid, Black, Laterite, Mountain, Red, Yellow).
* The **crop and fertilizer models** take the lab values and the soil type. When their suggestion contradicts the
  rules, the app shows a warning instead of hiding it.
* No public dataset pairs a soil photo with lab values, so the photo and the numbers are combined at prediction time.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React, plain CSS, PWA with a service worker |
| Backend | FastAPI, SQLAlchemy, MySQL, JWT login, reportlab for PDF |
| ML | PyTorch (EfficientNet-B0), scikit-learn random forests, OpenCV |
| Hosting | Vercel (frontend), laptop with Cloudflare Tunnel (backend demo) |

## What it does

| Feature | How |
|---|---|
| Soil health score and advice | Rule-based, using Soil Health Card ranges (`server/api/app/services/soil_analysis.py`) |
| Soil type from a photo | EfficientNet-B0 CNN, with a colour and texture random forest as fallback when torch is missing |
| Crop and fertilizer suggestions | Random forest models, merged with the photo's soil type. Crop advice also uses local weather (optional, from the user's location, not stored) |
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
| Crop (random forest) | Public crop dataset (2,200 rows, 22 crops): N, P, K, pH plus temperature, humidity and rainfall | accuracy **0.989**, **0.898** with 10% noise added to inputs (N, P, K, pH only: 0.757 and 0.625) | The jump comes from the weather inputs, which the app fills from the user's location. The public data is easy to separate, so this does not prove field accuracy |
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
