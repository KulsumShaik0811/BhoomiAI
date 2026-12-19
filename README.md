# BhoomiAI

**AI soil analysis and farm-ready advice, from a phone photo and six lab readings.**
A full-stack, installable web app (Next.js, FastAPI, MySQL, PyTorch) in English, Hindi and Kannada.

**Live demo (frontend):** https://bhoomi-ai-liart.vercel.app
The backend runs on my laptop behind a secure tunnel for demos, so the live link works only while it is switched on.
Screenshots below show every screen.

## The problem

A Soil Health Card is a table of numbers. Most farmers cannot tell from it what is wrong with their soil, how much
fertilizer to buy, or which crop suits their land, and an agriculture officer is not always within reach. Reports are in
English, and farmers rarely track how a field changes from one season to the next.

## What makes it more than a demo

* **Hybrid AI with a safety net.** A CNN reads the soil photo and ML models suggest crops and fertilizers, but a
  transparent rule engine (Soil Health Card ranges) has the final say. When an ML suggestion contradicts the rules, such
  as DAP for a soil already rich in phosphorus, the app warns the farmer instead of passing it on.
* **Weather-aware crop advice.** With one tap, local temperature, humidity and rainfall are fetched and fed to the crop
  model. Adding them lifted held-out accuracy from 0.757 to 0.989 (0.625 to 0.898 under input noise). The location is
  used once and never stored, and typing the values by hand works too.
* **Advice a farmer can act on.** Pick a crop and the app turns the ratings into kilograms, bags and rupees of urea,
  DAP and MOP for the farmer's field area, with editable prices and a sowing and top-dressing split.
* **Tracks change over seasons.** A trends page charts pH, N, P, K and organic matter across saved tests for each field
  and labels each as improving, declining or steady.
* **Built for low-literacy and low-connectivity use.** Hindi and Kannada screens and advice, read-aloud, a camera-first
  flow, an installable PWA and an offline notice page.
* **Honest about its limits.** Held-out metrics, the noisy-input test and the known weaknesses are listed in this README,
  and the tests run without a database.

## Features

| Feature | How it works |
|---|---|
| Soil health score and advice | Rule-based, from Soil Health Card ranges (`server/api/app/services/soil_analysis.py`) |
| Soil type from a photo | EfficientNet-B0 CNN (88.3% test accuracy, 7 soil types), with a colour and texture random forest as fallback when PyTorch is missing |
| Photo checks | Server-side validation, resizing and lighting normalisation with OpenCV before any model sees the image |
| Crop suggestions | Random forest on N, P, K, pH and local weather, re-weighted by the soil type from the photo |
| Fertilizer suggestions and safety check | Random forest, cross-checked against the rule ratings; conflicts become visible warnings |
| Fertilizer plan | Typical crop dose adjusted by soil rating, converted to urea, DAP and MOP quantity, bags and cost (`fertilizer_plan.py`) |
| Local weather | Open-Meteo through the backend; only three numbers are returned and no location is stored |
| History and trends | Save a test to see it as a card with photo and values; per-field trend charts with improving / declining / steady labels |
| Report and voice | PDF report (English); read-aloud in English, Hindi and Kannada using the device's voices |
| Languages | English, Hindi and Kannada for screens, advice and voice |
| Installable PWA | Web manifest, service worker, offline page and an Install button |
| Privacy | Analysis is stateless: nothing is stored until the user presses Save |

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
 soil photo ──► OpenCV checks ──► CNN (EfficientNet-B0) ──► soil type probabilities ─┐
                                                                                     ├─► crop and fertilizer models
 local weather (optional) ───────────────────────────────────────────────────────────┤        │
 six lab values ──► rule-based Soil Health Card analysis ────────────────────────────┘        ▼
                         │                                              suggestions + consistency check
                         ├─► score, ratings, actions                    (the rules win over the ML)
                         └─► fertilizer plan: kg, bags and ₹ per crop and field area
```

### Key design decisions

* **Rules are the source of truth, ML is advice.** The rule engine is explainable and checkable against published ranges.
  The ML output is shown with warnings wherever it disagrees.
* **Late fusion of photo and numbers.** No public dataset pairs a soil photo with lab values, so the photo's soil-type
  probabilities are combined with the lab-value models at prediction time, not learned jointly.
* **Maths on the server, display in the browser.** Ratings, the fertilizer plan and the weather summary are small pure
  functions with unit tests, so the numbers can be audited.
* **Privacy by default.** Analyze and the fertilizer plan store nothing. Coordinates are used for one weather request
  and are not saved. Only an explicit Save writes to the database, and every record belongs to its user.
* **Graceful degradation.** Without PyTorch the photo model falls back to a smaller one; without weather the crop model
  uses typical values and says so on screen.

## API overview (FastAPI, interactive docs at `/docs`)

| Endpoint | Purpose |
|---|---|
| `POST /auth/register`, `/auth/login`, `/auth/refresh`, `GET /auth/me` | JWT login with refresh tokens |
| `POST /soil/analyze` | Photo + six values (+ optional weather, crop): ratings, score, advice, ML suggestions. Stores nothing |
| `POST /soil/fertilizer-plan` | Kg, bags and ₹ cost of urea, DAP and MOP for a crop and area |
| `GET /soil/weather` | Recent temperature, humidity and monthly rainfall for coordinates |
| `POST /soil/report`, `GET /soil/tests/{id}/report` | PDF report for an unsaved or a saved analysis |
| `POST/GET /soil/tests`, `/soil/images` | Save and list tests and photos |

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React, plain CSS, PWA (manifest, service worker) |
| Backend | FastAPI, SQLAlchemy, MySQL, JWT, reportlab (PDF), pytest |
| ML | PyTorch (EfficientNet-B0), scikit-learn random forests, OpenCV, pandas |
| Data sources | Public soil photo and crop datasets, Open-Meteo weather |
| Hosting | Vercel (frontend), laptop with Cloudflare Tunnel (backend demo) |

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
These cover the rating thresholds, score, pH bands, the ML-versus-rules consistency check, the weather summary and the fertilizer plan maths (39 tests, no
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
* The per-crop fertilizer doses in the plan (`CROP_DOSE`) are typical national figures and **need an agronomist's confirmation**. Default prices are approximate and editable.
* Crop accuracy uses a public dataset with idealised weather per crop. The app feeds in recent local weather, so field accuracy will be lower than the held-out score.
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
python scripts\train_crop.py --features full   # N, P, K, pH + temperature, humidity, rainfall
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

## Roadmap (not built yet)

* Profit-ranked crop suggestions using market (mandi) prices
* Soil Health Card photo to auto-filled values (OCR)
* Docker, CI (GitHub Actions) and a permanent backend deployment
* Hindi and Kannada PDF, Sarvam AI voice, offline queue for forms
* A larger fertilizer dataset and more field photos for the weakest soil classes
