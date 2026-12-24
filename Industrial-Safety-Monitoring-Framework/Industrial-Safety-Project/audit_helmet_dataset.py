from pathlib import Path
from collections import Counter
from itertools import combinations
import hashlib

BASE_DIR = Path(__file__).resolve().parent
DATASET = BASE_DIR / "datasets" / "helmet"

SPLITS = ["train", "val", "test"]

CLASS_NAMES = {
    0: "Helmet compliant",
    1: "Helmet violation"
}

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp"
}

split_names = {}
split_hashes = {}

print("=" * 55)
print("SHEL5K DATASET AUDIT")
print("=" * 55)

for split in SPLITS:

    image_dir = DATASET / "images" / split
    label_dir = DATASET / "labels" / split

    if not image_dir.exists() or not label_dir.exists():
        raise FileNotFoundError(
            f"Dataset folder missing: {split}"
        )

    images = [
        p for p in image_dir.iterdir()
        if p.suffix.lower() in IMAGE_EXTENSIONS
    ]

    labels = list(label_dir.glob("*.txt"))

    image_names = {p.stem for p in images}
    label_names = {p.stem for p in labels}

    split_names[split] = image_names

    # Identify identical image files
    split_hashes[split] = {
        hashlib.sha256(p.read_bytes()).hexdigest()
        for p in images
    }

    counts = Counter()

    invalid_labels = 0
    empty_labels = 0

    for label in labels:

        lines = label.read_text(
            encoding="utf-8"
        ).splitlines()

        if not any(line.strip() for line in lines):
            empty_labels += 1

        for line in lines:

            if not line.strip():
                continue

            try:
                parts = line.split()

                if len(parts) != 5:
                    raise ValueError()

                class_id = int(parts[0])
                x, y, w, h = map(float, parts[1:])

                if class_id not in CLASS_NAMES:
                    raise ValueError()

                if not (
                    0 <= x <= 1
                    and 0 <= y <= 1
                    and 0 < w <= 1
                    and 0 < h <= 1
                    and x - w / 2 >= -0.000002
                    and y - h / 2 >= -0.000002
                    and x + w / 2 <= 1.000002
                    and y + h / 2 <= 1.000002
                ):
                    raise ValueError()

                counts[class_id] += 1

            except ValueError:
                invalid_labels += 1

    total = counts[0] + counts[1]

    print(f"\n--- {split.upper()} DATASET ---")

    print(f"Images: {len(images)}")
    print(f"Label files: {len(labels)}")

    print(f"Helmet compliant: {counts[0]}")
    print(f"Helmet violation: {counts[1]}")

    if total > 0:
        print(
            f"Compliant percentage: "
            f"{counts[0] / total * 100:.2f}%"
        )

        print(
            f"Violation percentage: "
            f"{counts[1] / total * 100:.2f}%"
        )

    if counts[1] > 0:
        print(
            f"Class imbalance ratio: "
            f"{counts[0] / counts[1]:.2f}:1"
        )

    print(f"Invalid annotations: {invalid_labels}")
    print(f"Empty label files: {empty_labels}")

    print(
        f"Images without labels: "
        f"{len(image_names - label_names)}"
    )

    print(
        f"Labels without images: "
        f"{len(label_names - image_names)}"
    )

    print(
        f"Duplicate image stems: "
        f"{len(images) - len(image_names)}"
    )

    print(
        f"Identical image copies within split: "
        f"{len(images) - len(split_hashes[split])}"
    )


print("\n" + "=" * 55)
print("DATASET LEAKAGE CHECK")
print("=" * 55)

for first, second in combinations(SPLITS, 2):

    name_overlap = (
        split_names[first] & split_names[second]
    )

    hash_overlap = (
        split_hashes[first] & split_hashes[second]
    )

    print(
        f"{first} vs {second}: "
        f"{len(name_overlap)} matching filenames, "
        f"{len(hash_overlap)} identical image hashes"
    )

print("\nDataset audit completed.")
print("No dataset files were modified.")