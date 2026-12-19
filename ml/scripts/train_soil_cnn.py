"""Train the soil-type CNN (transfer learning) from data/images_clean/<class>/*.jpg.

    pip install torch torchvision            # see https://pytorch.org for the Windows command
    python scripts/prepare_images.py
    python scripts/train_soil_cnn.py                         # EfficientNet-B0, 15 epochs
    python scripts/train_soil_cnn.py --arch resnet50 --epochs 20

Stage 1 trains only the new classification head on the frozen pretrained network. Stage 2
fine-tunes every layer at a lower learning rate. The best epoch (by validation accuracy) is kept.
Writes models/soil_cnn.pt, models/soil_cnn.json and reports/soil_cnn_*.

Colour jitter is kept mild on purpose: soil colour is one of the main signals.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bhoomi_ml.benchmark import duplicate_groups, group_holdout_split
from bhoomi_ml.cnn import ARCHS, IMAGENET_MEAN, IMAGENET_STD, build_cnn
from bhoomi_ml.common import DATA_IMAGES, DATA_IMAGES_CLEAN, MODELS_DIR, REPORTS_DIR, ensure_dirs, save_json
from bhoomi_ml.training import save_confusion_png

EXT = {".jpg", ".jpeg", ".png"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=None)
    ap.add_argument("--arch", choices=ARCHS, default="efficientnet_b0")
    ap.add_argument("--epochs", type=int, default=15)
    ap.add_argument("--freeze-epochs", type=int, default=3)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--img", type=int, default=224)
    ap.add_argument("--val-split", type=float, default=0.15)
    ap.add_argument("--test-split", type=float, default=0.15)
    ap.add_argument("--patience", type=int, default=5)
    ap.add_argument("--no-pretrained", action="store_true", help="do not download ImageNet weights")
    ap.add_argument("--no-group-split", action="store_true", help="plain stratified split (copies may leak into the test set)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    try:
        import numpy as np
        import torch
        import torch.nn as nn
        from PIL import Image
        from sklearn.metrics import classification_report
        from sklearn.model_selection import train_test_split
        from torch.utils.data import DataLoader, Dataset
        from torchvision import transforms as T
    except ImportError as exc:
        raise SystemExit(f"{exc}\nInstall PyTorch first: pip install torch torchvision") from exc

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    ensure_dirs()

    src = Path(args.data) if args.data else (DATA_IMAGES_CLEAN if DATA_IMAGES_CLEAN.is_dir() else DATA_IMAGES)
    class_dirs = sorted(p for p in src.iterdir() if p.is_dir()) if src.is_dir() else []
    classes = [d.name for d in class_dirs]
    paths, labels = [], []
    for i, d in enumerate(class_dirs):
        for f in sorted(d.rglob("*")):
            if f.suffix.lower() in EXT:
                paths.append(f)
                labels.append(i)
    counts = np.bincount(labels, minlength=len(classes)) if labels else np.array([])
    if len(classes) < 2 or counts.min() < 10:
        raise SystemExit(f"Need at least 2 classes with 10+ photos each in {src}. Found: {dict(zip(classes, counts.tolist()))}")
    print(f"{len(paths)} photos, classes: {dict(zip(classes, counts.tolist()))}")

    if args.no_group_split:
        hold = args.val_split + args.test_split
        p_tr, p_hold, y_tr, y_hold = train_test_split(paths, labels, test_size=hold, stratify=labels, random_state=args.seed)
        p_val, p_te, y_val, y_te = train_test_split(
            p_hold, y_hold, test_size=args.test_split / hold, stratify=y_hold, random_state=args.seed)
    else:
        # Near-identical photos stay on one side of the split, so the test score is not inflated by copies.
        groups, dup = duplicate_groups(paths, labels)
        print(f"Duplicate check: {dup['groups_with_copies']} groups of near-identical photos, "
              f"same photo in two classes: {dup.get('cross_class_pairs', 0)}")
        i_tr, i_val, i_te = group_holdout_split(labels, groups, seed=args.seed)
        pick = lambda idx: ([paths[i] for i in idx], [labels[i] for i in idx])
        (p_tr, y_tr), (p_val, y_val), (p_te, y_te) = pick(i_tr), pick(i_val), pick(i_te)
    print(f"Split: {len(p_tr)} train, {len(p_val)} validation, {len(p_te)} test photos")

    norm = T.Normalize(IMAGENET_MEAN, IMAGENET_STD)
    train_tf = T.Compose([
        T.RandomResizedCrop(args.img, scale=(0.5, 1.0)), T.RandomHorizontalFlip(), T.RandomVerticalFlip(),
        T.RandomRotation(20), T.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.15, hue=0.02),
        T.ToTensor(), norm])
    eval_tf = T.Compose([T.Resize((args.img, args.img)), T.ToTensor(), norm])

    class Photos(Dataset):
        def __init__(self, files, ys, tf):
            self.files, self.ys, self.tf = files, ys, tf

        def __len__(self):
            return len(self.files)

        def __getitem__(self, i):
            with Image.open(self.files[i]) as im:
                return self.tf(im.convert("RGB")), self.ys[i]

    # num_workers=0 avoids multiprocessing problems on Windows.
    mk = lambda f, y, tf, shuffle: DataLoader(Photos(f, y, tf), batch_size=args.batch, shuffle=shuffle,
                                              num_workers=0, drop_last=shuffle and len(f) > args.batch)
    dl_tr, dl_val, dl_te = mk(p_tr, y_tr, train_tf, True), mk(p_val, y_val, eval_tf, False), mk(p_te, y_te, eval_tf, False)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}. Architecture: {args.arch}")
    try:
        model, head = build_cnn(args.arch, len(classes), pretrained=not args.no_pretrained)
    except Exception as exc:
        raise SystemExit(f"Could not load pretrained weights ({exc}). Check your internet, or use --no-pretrained.") from exc
    model.to(device)

    w = torch.tensor(counts.sum() / (len(classes) * counts), dtype=torch.float32, device=device)
    loss_fn = nn.CrossEntropyLoss(weight=w, label_smoothing=0.05)

    def run(loader, optimizer=None):
        train = optimizer is not None
        model.train(train)
        tot_loss, correct, n = 0.0, 0, 0
        preds, truth = [], []
        with torch.set_grad_enabled(train):
            for x, y in loader:
                x, y = x.to(device), y.to(device)
                out = model(x)
                loss = loss_fn(out, y)
                if train:
                    optimizer.zero_grad()
                    loss.backward()
                    optimizer.step()
                tot_loss += loss.item() * len(y)
                correct += (out.argmax(1) == y).sum().item()
                n += len(y)
                preds += out.argmax(1).cpu().tolist()
                truth += y.cpu().tolist()
        return tot_loss / n, correct / n, preds, truth

    best_acc, best_loss, best_state, bad, history = -1.0, 1e9, None, 0, []
    optimizer = scheduler = None
    stage1 = min(args.freeze_epochs, args.epochs)
    for epoch in range(1, args.epochs + 1):
        if epoch == 1 and stage1 > 0:  # stage 1: head only
            for p in model.parameters():
                p.requires_grad = False
            for p in head.parameters():
                p.requires_grad = True
            optimizer = torch.optim.AdamW(head.parameters(), lr=1e-3, weight_decay=1e-4)
        if epoch == stage1 + 1 or (stage1 == 0 and epoch == 1):  # stage 2: everything
            for p in model.parameters():
                p.requires_grad = True
            optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
            scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, args.epochs - stage1))
            bad = 0
        t0 = time.time()
        tr_loss, tr_acc, _, _ = run(dl_tr, optimizer)
        va_loss, va_acc, _, _ = run(dl_val)
        if scheduler is not None and epoch > stage1:
            scheduler.step()
        history.append({"epoch": epoch, "train_loss": tr_loss, "train_acc": tr_acc, "val_loss": va_loss, "val_acc": va_acc})
        print(f"epoch {epoch:2d}/{args.epochs}  train {tr_acc:.3f} ({tr_loss:.3f})  val {va_acc:.3f} ({va_loss:.3f})  {time.time() - t0:.0f}s")
        if va_acc > best_acc or (va_acc == best_acc and va_loss < best_loss):
            best_acc, best_loss, bad = va_acc, va_loss, 0
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        elif epoch > stage1:
            bad += 1
            if bad >= args.patience:
                print("Early stopping: validation accuracy stopped improving.")
                break

    model.load_state_dict(best_state)
    _, te_acc, pred, truth = run(dl_te)
    print(f"Best validation accuracy {best_acc:.3f}. Held-out TEST accuracy {te_acc:.3f}")

    # Test-time augmentation: average the prediction over the photo and its two flips (soil has no "up").
    model.eval()
    tta_pred = []
    with torch.no_grad():
        for x, _ in dl_te:
            x = x.to(device)
            p = sum(torch.softmax(model(v), 1) for v in (x, x.flip(-1), x.flip(-2)))
            tta_pred += p.argmax(1).cpu().tolist()
    te_acc_tta = float(np.mean(np.array(tta_pred) == np.array(truth)))
    print(f"Test accuracy with flip averaging (TTA): {te_acc_tta:.3f} on {len(truth)} photos")

    torch.save(best_state, MODELS_DIR / "soil_cnn.pt")
    meta = {"arch": args.arch, "classes": classes, "img_size": args.img, "val_acc": best_acc, "test_acc": te_acc, "test_acc_tta": te_acc_tta, "test_photos": len(truth),
            "photos": len(paths), "per_class": dict(zip(classes, counts.tolist()))}
    save_json(MODELS_DIR / "soil_cnn.json", meta)
    save_json(REPORTS_DIR / "soil_cnn_metrics.json", {
        **meta, "history": history,
        "report": classification_report(truth, pred, target_names=classes, output_dict=True, zero_division=0)})
    save_confusion_png(truth, pred, list(range(len(classes))), REPORTS_DIR / "soil_cnn_confusion.png",
                       f"Soil CNN ({args.arch})", tick_labels=classes)
    print("Saved models/soil_cnn.pt, models/soil_cnn.json and reports/soil_cnn_*")


if __name__ == "__main__":
    main()
