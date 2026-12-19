# Soil photo model benchmark

1139 photos, 7 classes. Scored by 5-fold grouped cross-validation (duplicates kept together). Duplicate groups found: 22; same photo in two classes: 1.

| Model | Accuracy | 95% interval | Macro-F1 | Balanced acc. |
|---|---|---|---|---|
| vote_all+colour | 0.917 | 0.899 to 0.931 | 0.879 | 0.874 |
| all_embeddings+colour_lr | 0.910 | 0.892 to 0.926 | 0.867 | 0.860 |
| all_embeddings_lr | 0.903 | 0.885 to 0.919 | 0.861 | 0.858 |
| vote_top3 | 0.903 | 0.885 to 0.919 | 0.859 | 0.852 |
| vote_all_embeddings | 0.903 | 0.885 to 0.919 | 0.859 | 0.852 |
| vote_top2 | 0.899 | 0.880 to 0.915 | 0.853 | 0.848 |
| resnet50_lr | 0.888 | 0.868 to 0.905 | 0.840 | 0.838 |
| efficientnet_b0_lr | 0.883 | 0.863 to 0.901 | 0.832 | 0.833 |
| mobilenet_v3_large_lr | 0.878 | 0.858 to 0.896 | 0.830 | 0.835 |
| colour_texture_rf | 0.806 | 0.782 to 0.828 | 0.784 | 0.787 |

**Best:** vote_all+colour (accuracy 0.917). Per-class recall: {'alluvial': 0.571, 'arid': 0.907, 'black': 0.991, 'laterite': 0.902, 'mountain': 0.958, 'red': 0.925, 'yellow': 0.862}

Fine-tuned efficientnet_b0 from train_soil_cnn.py: test accuracy 0.883 on about 171 photos (95% interval 0.826 to 0.923), a single split, so only roughly comparable.