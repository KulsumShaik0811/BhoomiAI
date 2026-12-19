import numpy as np
import pytest
from PIL import Image

from bhoomi_ml.benchmark import (duplicate_groups, group_holdout_split, make_logreg, oof_probabilities, soft_vote,
                                 summarise, wilson_interval)


def _noise_image(path, seed, size=64):
    rng = np.random.default_rng(seed)
    Image.fromarray(rng.integers(0, 255, (size, size, 3), dtype=np.uint8)).save(path, quality=95)


def test_duplicates_are_grouped_and_cross_class_flagged(tmp_path):
    paths = []
    for i in range(6):
        p = tmp_path / f"a{i}.jpg"
        _noise_image(p, i)
        paths.append(p)
    # a recompressed, resized copy of image 0, filed under another class
    with Image.open(paths[0]) as im:
        im.resize((48, 48)).save(tmp_path / "copy.jpg", quality=60)
    paths.append(tmp_path / "copy.jpg")
    labels = [0, 0, 0, 1, 1, 1, 1]
    groups, info = duplicate_groups(paths, labels)
    assert groups[0] == groups[6]
    assert len(set(groups[:6])) == 6
    assert info["groups_with_copies"] == 1 and info["cross_class_pairs"] == 1


def test_wilson_interval_is_wider_for_small_samples():
    a, b = wilson_interval(88, 100), wilson_interval(880, 1000)
    assert (a[1] - a[0]) > (b[1] - b[0])
    assert a[0] < 0.88 < a[1]


def test_group_split_keeps_groups_together_and_covers_everything():
    rng = np.random.default_rng(0)
    y = np.repeat(np.arange(4), 70)
    groups = np.arange(len(y)) // 2  # pairs of copies
    tr, va, te = group_holdout_split(y, groups)
    assert not (set(groups[tr]) & set(groups[te])) and not (set(groups[tr]) & set(groups[va])) and not (set(groups[va]) & set(groups[te]))
    assert len(tr) + len(va) + len(te) == len(y)
    assert set(y[te]) == set(range(4))


def test_oof_pipeline_on_separable_data():
    rng = np.random.default_rng(1)
    y = np.repeat(np.arange(3), 60)
    X = rng.normal(size=(len(y), 20)) + np.eye(3)[y].repeat(7, axis=1)[:, :20] * 3
    groups = np.arange(len(y))
    probs, folds = oof_probabilities(X, y, groups, make_logreg, n_splits=4)
    s = summarise(probs, y, np.arange(3), folds)
    assert s["accuracy"] > 0.9 and s["ci95"][0] < s["accuracy"] <= s["ci95"][1]
    assert soft_vote([probs, probs]).shape == probs.shape


def test_ensemble_averages_members_in_class_order(tmp_path, monkeypatch):
    from sklearn.linear_model import LogisticRegression

    from bhoomi_ml.ensemble import SoilEnsemble

    rng = np.random.default_rng(0)
    y = np.array(["black", "red", "yellow"] * 30)
    emb = {"net_a": np.eye(3)[[0, 1, 2] * 30] * 4 + rng.normal(size=(90, 3)) * 0.3,
           "net_b": np.eye(3)[[0, 1, 2] * 30] * 4 + rng.normal(size=(90, 3)) * 0.3}
    members = [{"arch": a, "img": 224, "model": LogisticRegression(max_iter=500).fit(X, y)} for a, X in emb.items()]
    colour_x = rng.normal(size=(90, 3))
    bundle = {"classes": ["black", "red", "yellow"], "members": members, "colour_model": None, "tta": True}

    # a fake "network": returns the red-leaning embedding for any photo
    fake = lambda arch, rgb, size, tta: np.array([0.0, 4.0, 0.0])
    ens = SoilEnsemble(bundle, embed_fn=fake)
    probs = ens.predict(np.zeros((8, 8, 3), dtype=np.uint8))
    assert list(probs) == ["black", "red", "yellow"]
    assert abs(sum(probs.values()) - 1) < 1e-6
    assert max(probs, key=probs.get) == "red"
