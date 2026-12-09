"""End-to-end test of the whole pipeline on FAKE data, in a throw-away folder.

    python scripts/smoke_test.py

It never touches your real data/ or models/ folders. If this passes, the code works on your
machine, and any later problem is about the real data.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ML = Path(__file__).resolve().parents[1]


def run(env, *args):
    print(f"\n$ python {' '.join(args)}")
    r = subprocess.run([sys.executable, *args], cwd=ML, env=env, capture_output=True, text=True)
    print(r.stdout[-1500:])
    if r.returncode:
        print(r.stderr[-2500:])
        raise SystemExit(f"FAILED: {' '.join(args)}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "BHOOMI_ML_HOME": tmp, "PYTHONIOENCODING": "utf-8"}
        run(env, "scripts/make_synthetic.py")
        run(env, "scripts/prepare_data.py")
        run(env, "scripts/prepare_images.py")
        run(env, "scripts/train_crop.py", "--fast")
        run(env, "scripts/train_crop.py", "--fast", "--features", "full")  # with weather columns
        run(env, "scripts/train_fertilizer.py")
        run(env, "scripts/train_dose.py")
        run(env, "scripts/train_soil_baseline.py")

        try:
            import torch  # noqa: F401
            run(env, "scripts/train_soil_cnn.py", "--epochs", "2", "--freeze-epochs", "1", "--no-pretrained", "--batch", "16")
        except ImportError:
            print("\n[skip] torch not installed: CNN training not tested here")

        os.environ["BHOOMI_ML_HOME"] = tmp
        sys.path.insert(0, str(ML))
        import cv2

        from bhoomi_ml.engine import Engine

        eng = Engine()
        img = cv2.imread(str(next(Path(tmp, "data", "images", "black").glob("*.jpg"))))
        lab = dict(nitrogen=55, phosphorus=33, potassium=22, ph=6.0, organic_matter=0.5, moisture=44)
        out = eng.predict_all(lab, image_bgr=img, crop="rice")
        print("\nENGINE OUTPUT")
        for k, v in out.items():
            print(f"  {k}: {v}")
        assert out["soil"]["recognised"], "photo soil type should be recognised"
        assert out["crops"]["available"] and out["crops"]["used_photo"]
        assert out["fertilizer"]["available"] and out["fertilizer"]["used_photo"]
        assert out["dose"]["available"]
        weather = dict(temperature=27.0, humidity=75.0, rainfall=110.0)
        with_w = eng.predict_all(lab, image_bgr=img, crop=None, extras=weather)
        without_w = eng.predict_all(lab, image_bgr=img, crop=None)
        assert with_w["crops"]["available"] and without_w["crops"]["available"]
        print("  crops with weather   :", with_w["crops"].get("assumed"), with_w["crops"]["top"][:2])
        print("  crops without weather:", without_w["crops"].get("assumed"), without_w["crops"]["top"][:2])
        assert not with_w["crops"].get("assumed")
        assert {"temperature", "humidity", "rainfall"} <= set(without_w["crops"].get("assumed") or [])
        no_img = eng.predict_all(lab, image_bgr=None, crop=None)
        assert no_img["crops"]["available"] and not no_img["fertilizer"]["available"]
        print("\nSMOKE TEST PASSED")


if __name__ == "__main__":
    main()
