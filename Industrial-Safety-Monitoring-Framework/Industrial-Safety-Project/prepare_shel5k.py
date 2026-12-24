import os
import random
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

# --------------------------------------------------
# 1. Original SHEL5K folders
# --------------------------------------------------

RAW_DATASET = Path(
    r"C:\Users\user\Downloads\9rcv8mm682-4\9rcv8mm682-4\Safety Helmet Wearing Dataset"
)

IMAGE_FOLDER = RAW_DATASET / "Images"
ANNOTATION_FOLDER = RAW_DATASET / "Annotations"

# --------------------------------------------------
# 2. Output folder in your VS Code project
# --------------------------------------------------

OUTPUT_FOLDER = Path("datasets/helmet")

# --------------------------------------------------
# 3. Classes we want
# --------------------------------------------------

CLASS_MAP = {
    "person_with_helmet": 0,
    "person_no_helmet": 1,
}

# --------------------------------------------------
# 4. Train / validation / test split
# --------------------------------------------------

TRAIN_RATIO = 0.80
VAL_RATIO = 0.10
TEST_RATIO = 0.10

RANDOM_SEED = 42
random.seed(RANDOM_SEED)

# --------------------------------------------------
# Create output folders
# --------------------------------------------------

for split in ["train", "val", "test"]:
    (OUTPUT_FOLDER / "images" / split).mkdir(parents=True, exist_ok=True)
    (OUTPUT_FOLDER / "labels" / split).mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# Convert Pascal VOC bounding box to YOLO
# --------------------------------------------------

def convert_bbox(xmin, ymin, xmax, ymax, img_width, img_height):
    x_center = ((xmin + xmax) / 2.0) / img_width
    y_center = ((ymin + ymax) / 2.0) / img_height

    width = (xmax - xmin) / img_width
    height = (ymax - ymin) / img_height

    return x_center, y_center, width, height


# --------------------------------------------------
# Read all XML files
# --------------------------------------------------

valid_samples = []

class_counts = {
    0: 0,
    1: 0,
}

for xml_file in ANNOTATION_FOLDER.glob("*.xml"):

    tree = ET.parse(xml_file)
    root = tree.getroot()

    filename_tag = root.find("filename")

    if filename_tag is None:
        continue

    image_name = filename_tag.text.strip()
    image_path = IMAGE_FOLDER / image_name

    if not image_path.exists():
        print(f"Missing image: {image_name}")
        continue

    size = root.find("size")

    if size is None:
        continue

    img_width = int(size.find("width").text)
    img_height = int(size.find("height").text)

    yolo_labels = []

    for obj in root.findall("object"):

        class_name = obj.find("name").text.strip()

        # Ignore classes we do not need
        if class_name not in CLASS_MAP:
            continue

        class_id = CLASS_MAP[class_name]

        bbox = obj.find("bndbox")

        xmin = float(bbox.find("xmin").text)
        ymin = float(bbox.find("ymin").text)
        xmax = float(bbox.find("xmax").text)
        ymax = float(bbox.find("ymax").text)

        x_center, y_center, width, height = convert_bbox(
            xmin,
            ymin,
            xmax,
            ymax,
            img_width,
            img_height,
        )

        yolo_labels.append(
            f"{class_id} "
            f"{x_center:.6f} "
            f"{y_center:.6f} "
            f"{width:.6f} "
            f"{height:.6f}"
        )

        class_counts[class_id] += 1

    # Only keep images containing one of our two target classes
    if yolo_labels:
        valid_samples.append(
            {
                "image": image_path,
                "labels": yolo_labels,
            }
        )

# --------------------------------------------------
# Shuffle dataset
# --------------------------------------------------

random.shuffle(valid_samples)

total = len(valid_samples)

train_end = int(total * TRAIN_RATIO)
val_end = train_end + int(total * VAL_RATIO)

train_samples = valid_samples[:train_end]
val_samples = valid_samples[train_end:val_end]
test_samples = valid_samples[val_end:]

# --------------------------------------------------
# Save images + YOLO labels
# --------------------------------------------------

def save_split(samples, split_name):

    image_output = OUTPUT_FOLDER / "images" / split_name
    label_output = OUTPUT_FOLDER / "labels" / split_name

    for sample in samples:

        image_path = sample["image"]

        # Copy image
        shutil.copy2(
            image_path,
            image_output / image_path.name
        )

        # Create matching .txt label
        label_filename = image_path.stem + ".txt"

        with open(
            label_output / label_filename,
            "w",
            encoding="utf-8",
        ) as file:

            file.write("\n".join(sample["labels"]))


save_split(train_samples, "train")
save_split(val_samples, "val")
save_split(test_samples, "test")

# --------------------------------------------------
# Final summary
# --------------------------------------------------

print("\nSHEL5K preparation complete!")
print("--------------------------------")
print(f"Usable images: {total}")
print(f"Train images: {len(train_samples)}")
print(f"Validation images: {len(val_samples)}")
print(f"Test images: {len(test_samples)}")

print("\nAnnotations:")
print(f"Helmet compliant: {class_counts[0]}")
print(f"Helmet violation: {class_counts[1]}")