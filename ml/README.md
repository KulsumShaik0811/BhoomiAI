# BhoomiAI machine learning

Predicts crops and fertilizer from **lab values + a soil photo**.

```
 soil photo ──► CNN / baseline ──► soil type probabilities ─┐
                                                            ├─► fertilizer model (soil type is an input)
 lab values ─► unit conversion ─────────────────────────────┤
                                                            └─► crop model ──► re-weighted by soil type
```

## Why the photo and the numbers are merged at prediction time

No public dataset pairs a soil photo with its lab values, so one network cannot be trained on both.
Instead the photo model predicts a **soil type**, and that feeds the models trained on tables:

* **Fertilizer model**: trained with soil type as an input. At prediction time its output is averaged
  over the photo model's soil-type probabilities, so an unsure photo gives a hedged answer.
* **Crop model**: the public crop datasets have no soil type, so the photo re-weights the crop
  probabilities with a soil-to-crop suitability table (`bhoomi_ml/fusion.py`). That table is a
  starting point from general agronomy. **Have an agronomist or your mentor confirm it.**

## Datasets

I could open and confirm the first four pages. The two Kaggle datasets I could not open from here, so check
them yourself.

| Use | Dataset | Size / content | Licence and access | Caveat |
|---|---|---|---|---|
| Soil photos | **SoilClass** (Mendeley, DOI 10.17632/6mx34nshm4.1) | 552 phone photos, 5 classes | CC BY 4.0, download button on the page | Classes are only "Type 1" to "Type 5", with **no soil names**, so they cannot be merged with lab values. Fine for practising the CNN. |
| Soil photos | **IRSID** (IEEE DataPort, Indian soils) | Phone photos, 5 texture classes: sand, clay, sandy loam, loam, loamy sand | CC BY 4.0, **needs an IEEE DataPort login or subscription** | Two regions of Andhra Pradesh only. Texture classes, not Black/Red/Alluvial. |
| Dose (rice) | **AgriNet** (Mendeley, DOI 10.17632/c7tr9j78td.1) | 258 samples, Bareilly UP. pH, EC, OC, N, P, K, micronutrients. Targets `Target_Urea/DAP/MOP` | CC BY 4.0 | Targets come from STCR formulas (alluvial soil, 5.5 t/ha rice), units not stated. |
| Crop | **Crop recommendation** (Mendeley, DOI 10.17632/vynxnppr7j.1, Tamil Nadu) | Has soil type, pH, N, P, K, temperature, humidity, season | CC BY 4.0 | Partly synthetic (generated with CTGAN). Column layout differs; use `--crop-rename`. |
| Crop | Kaggle "Crop Recommendation Dataset" | Commonly 2,200 rows, 22 crops, N P K temperature humidity pH rainfall | Check on Kaggle (login needed) | **Not verified by me.** Very easy to separate, so a high score proves little. |
| Fertilizer | Kaggle "Fertilizer Prediction" | Commonly about 100 rows: soil type, crop, N, P, K, moisture to fertilizer name | Check on Kaggle | **Not verified by me.** Tiny dataset. |

**Your best long-term data is your own.** The app already stores photos and lab values per user. Label
field photos with the soil type from a soil-testing lab or your district soil survey map, and you will have
the first dataset that really pairs both.

### Units: read this before trusting a number
Public datasets rarely say what units N, P and K use, and they often differ from the soil health card units
the app uses (kg/ha). `prepare_data.py` decides per dataset (`--scale auto`):
* values already look like card units: used as they are;
* otherwise the card's "low" and "high" cut-offs are mapped onto the dataset's 33rd and 67th percentiles
  (`to_dataset_scale` in `common.py`). This is a **heuristic**; say so in your report.

## Run it

```powershell
cd C:\Users\moham\BhoomiAI\ml
python -m venv .venv ; .venv\Scripts\activate
pip install -r requirements-ml.txt

python scripts\smoke_test.py          # 1. full pipeline on FAKE data, in a temp folder: must print SMOKE TEST PASSED

# 2. put the real files in data\raw\ : crop_recommendation.csv, fertilizer.csv, agrinet.csv
python scripts\prepare_data.py        #    clean, de-duplicate, range-check -> data\processed, reports\data_quality.json
python scripts\train_crop.py
python scripts\train_fertilizer.py
python scripts\train_dose.py

# 3. photos: data\images\<soil_type>\*.jpg   (folder names: black, red, alluvial, laterite, sandy, loamy, clay)
python scripts\prepare_images.py      #    drops unreadable / tiny / duplicate photos
python scripts\train_soil_baseline.py #    colour + texture classifier (no torch needed)
pip install torch torchvision         #    see pytorch.org for the right Windows command
python scripts\train_soil_cnn.py      #    EfficientNet-B0 transfer learning (--arch resnet50 also works)
```

Different column names? `python scripts\prepare_data.py --crop-rename "Crop Name=crop" "Nitro=nitrogen"`.
The script prints the columns it found if something is missing.

After training, call `POST /soil/ml/reload` (or restart the API). The app then uses the models automatically.
The **CNN is used when `models/soil_cnn.pt` exists and torch is installed; otherwise the baseline is used.**

## Reading the results honestly

* `reports/*_metrics.json` hold held-out scores. Look at `accuracy_with_10pct_noise` (crop) and
  `accuracy_with_20pct_wrong_soil` (fertilizer): they show how the model copes with lab error and photo mistakes.
* High crop accuracy on the public datasets is expected and **does not prove field accuracy**.
* The fertilizer dataset is tiny: report cross-validation with its error bars, not a single number.
* The dose model recovers the STCR formula. Cite the formula; present the model as a fast approximation.
* The CNN script needs torch and could not be run where this code was written. It is the one part you
  are first to test: run it on SoilClass with `--epochs 3` first to check it works.
* Not yet built: Grad-CAM and SHAP explanations (listed in your project spec).
