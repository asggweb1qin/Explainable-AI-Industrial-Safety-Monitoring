import os
import xml.etree.ElementTree as ET

# Change this if your extracted folder is somewhere else
ANNOTATION_FOLDER = r"C:\Users\user\Downloads\9rcv8mm682-4\9rcv8mm682-4\Safety Helmet Wearing Dataset\Annotations"

classes = set()
xml_count = 0

for filename in os.listdir(ANNOTATION_FOLDER):
    if filename.lower().endswith(".xml"):
        xml_count += 1

        xml_path = os.path.join(ANNOTATION_FOLDER, filename)

        tree = ET.parse(xml_path)
        root = tree.getroot()

        for obj in root.findall("object"):
            name = obj.find("name").text.strip()
            classes.add(name)

print(f"XML files checked: {xml_count}")
print("\nClasses found:")

for name in sorted(classes):
    print("-", name)