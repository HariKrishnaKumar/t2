
import os
import tkinter as tk
from tkinter import messagebox, ttk
import cv2
import csv
import numpy as np
import pyttsx3
import face_recognition

# Initialize text-to-speech engine
engine = pyttsx3.init()
engine.setProperty('rate', 150)

# File paths
SAVE_PATH = "data/data_faces_from_camera"
CSV_PATH = "student_info.csv"
HEADERS = ['ID', 'Name', 'Branch', 'Year', 'Phone']

# Ensure save directory exists
os.makedirs(SAVE_PATH, exist_ok=True)

# Create CSV with headers if not exists
if not os.path.exists(CSV_PATH) or os.stat(CSV_PATH).st_size == 0:
    with open(CSV_PATH, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)

# GUI window
root = tk.Tk()
root.title("Student Registration")
root.geometry("600x650")
root.configure(bg='lightblue')

container = tk.Frame(root, bg='lightblue')
container.place(relx=0.5, rely=0.45, anchor='center')

fields = {}
font_big = ("Helvetica", 14)

def create_label_entry(field, row, default_value=""):
    label = tk.Label(container, text=field, bg='lightblue', font=font_big)
    label.grid(row=row, column=0, sticky='w', padx=10, pady=10)
    entry = tk.Entry(container, font=font_big)
    entry.insert(0, default_value)
    entry.grid(row=row, column=1, padx=10, pady=10)
    fields[field] = entry

create_label_entry("Name", 0)
create_label_entry("ID", 1)

# Dropdowns
branch_var = tk.StringVar()
branch_choices = ["MCA", "BCA", "CS", "IT"]
tk.Label(container, text="Branch", bg='lightblue', font=font_big).grid(row=2, column=0, sticky='w', padx=10, pady=10)
branch_menu = ttk.Combobox(container, textvariable=branch_var, values=branch_choices, state="readonly", font=font_big)
branch_menu.grid(row=2, column=1, padx=10, pady=10)
branch_menu.current(0)

year_var = tk.StringVar()
year_choices = ["I Year", "II Year", "III Year"]
tk.Label(container, text="Year", bg='lightblue', font=font_big).grid(row=3, column=0, sticky='w', padx=10, pady=10)
year_menu = ttk.Combobox(container, textvariable=year_var, values=year_choices, state="readonly", font=font_big)
year_menu.grid(row=3, column=1, padx=10, pady=10)
year_menu.current(0)

create_label_entry("Parent Phone", 4, "+91")

def is_unique_id(student_id):
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, 'r') as f:
            reader = csv.reader(f)
            next(reader, None)
            for row in reader:
                if row and row[0].strip() == student_id:
                    return False
    return True

def capture_and_save(student_id, student_name):
    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        messagebox.showerror("Camera Error", "Could not open webcam.")
        engine.say("Webcam not detected")
        engine.runAndWait()
        return False

    saved = False
    img_count = 0
    path = os.path.join(SAVE_PATH, student_id.strip())
    os.makedirs(path, exist_ok=True)

    while img_count < 20:
        ret, frame = cam.read()
        if not ret:
            break

        face_locations = face_recognition.face_locations(frame)
        for (top, right, bottom, left) in face_locations:
            face_img = frame[top:bottom, left:right]
            img_path = os.path.join(path, f"{img_count}.jpg")
            cv2.imwrite(img_path, face_img)
            img_count += 1

            cv2.putText(frame, f"Image {img_count}/20", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.imshow("Capturing Face", frame)

        if img_count >= 20 or cv2.waitKey(300) & 0xFF == ord('q'):
            break

    cam.release()
    cv2.destroyAllWindows()
    return img_count > 0

def submit():
    name = fields['Name'].get().strip()
    student_id = fields['ID'].get().strip()
    phone = fields['Parent Phone'].get().strip()

    if not name or not student_id or not phone.startswith('+91') or len(phone) != 13:
        messagebox.showerror("Error", "Please fill all fields correctly.")
        engine.say("Please fill all fields correctly")
        engine.runAndWait()
        return

    if branch_var.get() not in branch_choices or year_var.get() not in year_choices:
        messagebox.showerror("Error", "Invalid dropdown selection.")
        engine.say("Invalid dropdown selection")
        engine.runAndWait()
        return

    if not is_unique_id(student_id):
        messagebox.showerror("Duplicate ID", "Student ID already exists!")
        engine.say("Student ID already exists")
        engine.runAndWait()
        return

    success = capture_and_save(student_id, name)
    if not success:
        return

    cleaned_row = [
        student_id.replace(',', '').strip(),
        name.replace(',', '').strip(),
        branch_var.get().replace(',', '').strip(),
        year_var.get().replace(',', '').strip(),
        phone.replace(',', '').strip()
    ]

    with open(CSV_PATH, 'a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(cleaned_row)

    messagebox.showinfo("Success", "Registration Successful!")
    engine.say("Registration successful")
    engine.runAndWait()

def preview_students():
    if not os.path.exists(CSV_PATH):
        messagebox.showwarning("No Data", "No registered students to show.")
        return

    top = tk.Toplevel(root)
    top.title("Registered Students")
    top.geometry("700x400")

    tree = ttk.Treeview(top, columns=HEADERS, show='headings')
    for h in HEADERS:
        tree.heading(h, text=h)
        tree.column(h, width=100)
    tree.pack(expand=True, fill='both')

    with open(CSV_PATH, 'r') as f:
        reader = csv.reader(f)
        next(reader)
        for row in reader:
            if row and len(row) == len(HEADERS):
                tree.insert('', 'end', values=row)

def open_csv():
    if os.path.exists(CSV_PATH):
        try:
            os.startfile(CSV_PATH)
        except Exception as e:
            messagebox.showerror("Error", f"Unable to open file: {e}")
    else:
        messagebox.showwarning("File Not Found", "student_info.csv not found.")

tk.Button(container, text="Submit", command=submit, bg="green", fg="white", font=font_big).grid(row=5, column=0, columnspan=2, pady=10)
tk.Button(container, text="Preview Students", command=preview_students, bg="blue", fg="white", font=font_big).grid(row=6, column=0, columnspan=2, pady=5)
tk.Button(container, text="Open CSV File", command=open_csv, bg="purple", fg="white", font=font_big).grid(row=7, column=0, columnspan=2, pady=5)

root.mainloop()
