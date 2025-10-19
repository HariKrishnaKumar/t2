import os
import csv
import face_recognition
import numpy as np

DATASET_PATH = 'data/data_faces_from_camera'
OUTPUT_CSV = 'features_all.csv'

# Define CSV header
header = ['ID'] + [f'feature_{i}' for i in range(128)]

# Create CSV with header if missing or empty
if not os.path.exists(OUTPUT_CSV) or os.stat(OUTPUT_CSV).st_size == 0:
    with open(OUTPUT_CSV, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
    print("✅ Header written to features_all.csv")

# Load existing IDs to avoid duplicates
existing_ids = set()
with open(OUTPUT_CSV, 'r') as f:
    reader = csv.reader(f)
    try:
        next(reader)  # Skip header
        for row in reader:
            if row:
                existing_ids.add(row[0])
    except StopIteration:
        pass  # No data rows yet

# Process face images
for student_id in os.listdir(DATASET_PATH):
    student_path = os.path.join(DATASET_PATH, student_id)
    if not os.path.isdir(student_path):
        continue

    if student_id in existing_ids:
        print(f"⏩ Skipping {student_id}, already processed")
        continue

    encodings = []

    for image_name in os.listdir(student_path):
        img_path = os.path.join(student_path, image_name)
        img = face_recognition.load_image_file(img_path)
        faces = face_recognition.face_encodings(img)

        if faces:
            encodings.append(faces[0])

    if encodings:
        avg_encoding = np.mean(encodings, axis=0)
        row = [student_id] + list(avg_encoding)

        with open(OUTPUT_CSV, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(row)

        print(f"✅ Features saved for {student_id}")
    else:
        print(f"❌ No face found for {student_id}")
