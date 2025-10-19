
import os
import csv
import face_recognition
import numpy as np
import cv2
from datetime import datetime
import pyttsx3
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
from sms_utils import send_sms

FEATURES_CSV = 'features_all.csv'
STUDENT_INFO_CSV = 'student_info.csv'
ATTENDANCE_CSV = 'Attendance.csv'
LOG_FILE = 'session_log.txt'

SESSION_DURATION_MINUTES = 30

engine = pyttsx3.init()
engine.setProperty('rate', 150)

known_encodings, known_ids = [], []
print("✅ Loading encodings from features_all.csv")
with open(FEATURES_CSV, 'r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        if len(row) >= 129:
            known_ids.append(row[0])
            known_encodings.append(np.array(row[1:], dtype='float'))
print(f"✅ Loaded {len(known_encodings)} encodings")

students = {}
subjects_set = set()
if os.path.exists(STUDENT_INFO_CSV):
    with open(STUDENT_INFO_CSV, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            phone = str(row['Phone']).strip()
            if phone and phone.startswith('+91'):
                students[row['ID']] = [
                    row['Name'], row['Branch'], row['Year'], phone
                ]
                subjects_set.update([
                    "Python", "DBMS", "AI", "Machine Learning",
                    "Cloud Computing", "Cyber Security"
                ])

subjects = sorted(subjects_set)

if not os.path.exists(ATTENDANCE_CSV) or os.stat(ATTENDANCE_CSV).st_size == 0:
    with open(ATTENDANCE_CSV, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['ID', 'Name', 'Branch', 'Year', 'Subject', 'Date', 'Time', 'Status'])

today = datetime.now().strftime('%Y-%m-%d')
all_ids_today = set(students.keys())
present_today = set()
marked_ids = set()
force_quit = False

def mark_present(student_id, name, branch, year):
    def submit_attendance():
        subject = subject_var.get().strip()
        if not subject:
            subject = subjects[0]
        now = datetime.now()
        date, time_str = now.strftime('%Y-%m-%d'), now.strftime('%H:%M:%S')
        with open(ATTENDANCE_CSV, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([student_id, name, branch, year, subject, date, time_str, 'Present'])
        with open(LOG_FILE, 'a') as log:
            log.write(f"[PRESENT] {student_id} - {name} at {time_str}\n")
        messagebox.showinfo("Success", f"Attendance marked for {name} in {subject}")
        engine.say("Attendance marked successfully")
        engine.runAndWait()
        win.destroy()
        present_today.add(student_id)
        marked_ids.add(student_id)

    engine.say(f"Welcome {name}")
    engine.runAndWait()

    win = tk.Tk()
    win.title("Mark Attendance")
    win.geometry("400x350")
    tk.Label(win, text=f"ID: {student_id}", font=("Arial", 12)).pack(pady=5)
    tk.Label(win, text=f"Name: {name}", font=("Arial", 12)).pack(pady=5)
    tk.Label(win, text=f"Branch: {branch}", font=("Arial", 12)).pack(pady=5)
    tk.Label(win, text=f"Year: {year}", font=("Arial", 12)).pack(pady=5)
    tk.Label(win, text="Select Subject:", font=("Arial", 12)).pack(pady=10)

    subject_var = tk.StringVar(win)
    subject_dropdown = ttk.Combobox(win, textvariable=subject_var, values=subjects, state="readonly")
    subject_dropdown.pack(pady=5)
    subject_dropdown.current(0)

    tk.Button(win, text="Submit", command=submit_attendance, bg="green", fg="white").pack(pady=20)
    win.mainloop()

def end_session(cap, root):
    global force_quit
    force_quit = True
    cap.release()
    root.destroy()

def start_session():
    global force_quit
    cap = cv2.VideoCapture(0)
    start_time = time.time()
    session_end_time = start_time + SESSION_DURATION_MINUTES * 60

    def update_timer():
        while not force_quit and time.time() < session_end_time:
            remaining = int(session_end_time - time.time())
            timer_label.config(text=f"Session Time Left: {remaining} sec")
            time.sleep(1)
        if not force_quit:
            end_session(cap, root)

    def run_camera():
        while not force_quit and time.time() < session_end_time:
            ret, frame = cap.read()
            if not ret:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            boxes = face_recognition.face_locations(rgb)
            encodings = face_recognition.face_encodings(rgb, boxes)
            for encoding, (top, right, bottom, left) in zip(encodings, boxes):
                matches = face_recognition.compare_faces(known_encodings, encoding)
                face_distances = face_recognition.face_distance(known_encodings, encoding)
                best_match_index = np.argmin(face_distances) if len(face_distances) else -1
                if best_match_index != -1 and matches[best_match_index]:
                    student_id = known_ids[best_match_index]
                    if student_id not in marked_ids and student_id in students:
                        name, branch, year, phone = students[student_id]
                        mark_present(student_id, name, branch, year)
                        marked_ids.add(student_id)
                    cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)
                    cv2.putText(frame, student_id, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                else:
                    cv2.rectangle(frame, (left, top), (right, bottom), (0, 0, 255), 2)
                    cv2.putText(frame, "Unknown", (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            cv2.imshow('Attendance Camera', frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                end_session(cap, root)
                break
        cap.release()
        cv2.destroyAllWindows()
        now = datetime.now()
        date, time_str = now.strftime('%Y-%m-%d'), now.strftime('%H:%M:%S')
        absentees = all_ids_today - marked_ids
        with open(ATTENDANCE_CSV, 'a', newline='') as f:
            writer = csv.writer(f)
            for student_id in absentees:
                if student_id in students:
                    name, branch, year, phone = students[student_id]
                    writer.writerow([student_id, name, branch, year, "NotSelected", date, time_str, 'Absent'])
                    try:
                        send_sms(phone, f"Dear Parent, your child {name} was absent on {date}.")
                    except Exception as e:
                        print(f"❌ Failed to send SMS to {phone}. Error: {e}")
                    with open(LOG_FILE, 'a') as log:
                        log.write(f"[ABSENT] {student_id} - {name} at {time_str}\n")
        print("📤 Attendance and SMS complete.")

    root = tk.Tk()
    root.title("Live Attendance Session")
    root.geometry("400x200")
    timer_label = tk.Label(root, text="Session Time Left: -- sec", font=("Arial", 14))
    timer_label.pack(pady=20)
    tk.Button(root, text="Quit Session", command=lambda: end_session(cap, root), bg="green", fg="white",
              font=("Arial", 12)).pack(pady=10)
    threading.Thread(target=update_timer).start()
    threading.Thread(target=run_camera).start()
    root.mainloop()

def launch_gui():
    gui = tk.Tk()
    gui.title("Start Attendance Session")
    gui.geometry("400x200")
    tk.Label(gui, text="Click to start session for attendance", font=("Arial", 14)).pack(pady=20)
    tk.Button(gui, text="Start Session", command=lambda: [gui.destroy(), start_session()], bg="blue", fg="white",
              font=("Arial", 12)).pack(pady=10)
    gui.mainloop()

launch_gui()
