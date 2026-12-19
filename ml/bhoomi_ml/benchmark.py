"""Tools for comparing soil-photo models fairly (no torch needed here).

Why: with ~1,200 photos a single 15% test split is only ~180 images, so an accuracy figure has a 95% margin of
about +-5 points, and public datasets often hold near-duplicate photos that leak between train and test.
So we (1) find duplicate groups and keep each group on one side of every split, and (2) score every model with
grouped, stratified k-fold cross-validation over ALL photos, which gives a much steadier number.
"""

from __future__ import annotations

import warnings

import numpy as np

warnings.filterwarnings("ignore", category=FutureWarning)  # scikit-learn deprecation notices, not problems


# ---------- near-duplicate photos ----------
def dhash_bits(path, size: int = 16) -> np.ndarray:
    """256 bits for size=16: does brightness rise left to right, on a tiny grayscale copy."""
    from PIL import Image

    with Image.open(path) as im:
        g = np.asarray(im.convert("L").resize((size + 1, size), Image.LANCZOS), dtype=np.int16)
    return (g[:, 1:] > g[:, :-1]).ravel()


def duplicate_groups(paths, labels=None, max_bits: int = 12, size: int = 16):
    """Group photos that are near-identical (copies, resizes, re-compressions).

    Returns (group_id per photo, info). info lists how many groups have >1 photo and any pairs that sit in
    DIFFERENT classes, which means the same photo is filed under two soil types (a labelling problem).
    """
    n = len(paths)
    bits = np.stack([dhash_bits(p, size) for p in paths]).astype(np.int16) * 2 - 1  # +-1
    nb = bits.shape[1]
    dist = (nb - bits @ bits.T) // 2  # Hamming distance
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    ii, jj = np.where(np.triu(dist <= max_bits, k=1))
    for a, b in zip(ii, jj):
        parent[find(a)] = find(b)
    roots = [find(i) for i in range(n)]
    ids = {r: k for k, r in enumerate(dict.fromkeys(roots))}
    groups = np.array([ids[r] for r in roots])
    sizes = np.bincount(groups)
    info = {"photos": n, "groups": int(len(sizes)), "groups_with_copies": int((sizes > 1).sum()),
            "photos_in_copy_groups": int(sizes[sizes > 1].sum()), "largest_group": int(sizes.max())}
    if labels is not None:
        lab = np.asarray(labels)
        cross = [(int(a), int(b)) for a, b in zip(ii, jj) if lab[a] != lab[b]]
        info["cross_class_pairs"] = len(cross)
        info["cross_class_examples"] = [(str(paths[a]), str(paths[b])) for a, b in cross[:5]]
    return groups, info


# ---------- fair scoring ----------
def wilson_interval(correct: int, n: int, z: float = 1.96):
    if n == 0:
        return 0.0, 0.0
    p = correct / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return float(centre - half), float(centre + half)


def make_logreg():
    from sklearn.linear_model import LogisticRegressionCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return make_pipeline(StandardScaler(), LogisticRegressionCV(
        Cs=[0.003, 0.01, 0.03, 0.1, 0.3, 1.0], cv=3, max_iter=3000, class_weight="balanced", n_jobs=-1))


def make_forest(seed: int = 42):
    from sklearn.ensemble import RandomForestClassifier

    return RandomForestClassifier(400, n_jobs=-1, class_weight="balanced", random_state=seed)


def oof_probabilities(X: np.ndarray, y: np.ndarray, groups: np.ndarray, make_model, n_splits: int = 5, seed: int = 42):
    """Out-of-fold class probabilities: every photo is predicted by a model that never saw it
    or any of its duplicates. Returns (probs [n, classes], fold index per photo)."""
    from sklearn.base import clone
    from sklearn.model_selection import StratifiedGroupKFold

    classes = np.unique(y)
    probs = np.zeros((len(y), len(classes)))
    fold_of = np.zeros(len(y), dtype=int)
    cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    for k, (tr, te) in enumerate(cv.split(X, y, groups)):
        model = clone(make_model()) if hasattr(make_model(), "get_params") else make_model()
        model.fit(X[tr], y[tr])
        p = model.predict_proba(X[te])
        # a class missing from a training fold would shift columns; map by model.classes_
        for col, c in enumerate(model.classes_):
            probs[te, int(np.where(classes == c)[0][0])] = p[:, col]
        fold_of[te] = k
    return probs, fold_of


def summarise(probs: np.ndarray, y: np.ndarray, classes, fold_of: np.ndarray | None = None) -> dict:
    from sklearn.metrics import balanced_accuracy_score, f1_score

    pred = np.asarray(classes)[probs.argmax(1)]
    correct = int((pred == y).sum())
    lo, hi = wilson_interval(correct, len(y))
    out = {
        "accuracy": round(correct / len(y), 4), "ci95": [round(lo, 4), round(hi, 4)],
        "macro_f1": round(float(f1_score(y, pred, average="macro")), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y, pred)), 4),
        "recall_per_class": {str(c): round(float((pred[y == c] == c).mean()), 3) for c in classes},
    }
    if fold_of is not None:
        accs = [float((pred[fold_of == k] == y[fold_of == k]).mean()) for k in np.unique(fold_of)]
        out["fold_accuracy_std"] = round(float(np.std(accs)), 4)
    return out


def soft_vote(prob_list, weights=None) -> np.ndarray:
    w = np.ones(len(prob_list)) if weights is None else np.asarray(weights, dtype=float)
    return sum(wi * p for wi, p in zip(w, prob_list)) / w.sum()


def group_holdout_split(labels, groups, seed: int = 42, folds: int = 7):
    """Train / validation / test indices (about 71 / 14 / 14 %) that keep duplicate groups together and
    keep class proportions. Replacement for a plain stratified split when copies may exist."""
    from sklearn.model_selection import StratifiedGroupKFold

    y = np.asarray(labels)
    parts = [te for _, te in StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=seed).split(np.zeros(len(y)), y, groups)]
    test, val = parts[0], parts[1]
    train = np.concatenate(parts[2:])
    return np.sort(train), np.sort(val), np.sort(test)
