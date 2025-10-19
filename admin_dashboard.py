import csv
import os
import tkinter as tk
from tkinter import messagebox, ttk, filedialog
from datetime import datetime
from PIL import Image, ImageTk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from twilio.rest import Client


TWILIO_ACCOUNT_SID = 'ACbfffe431ce7211302830f6cfe93151a8'
TWILIO_AUTH_TOKEN = '63c656aa9334e78158fabfcaa3f21cf7'
TWILIO_PHONE_NUMBER = '+15075854769'  # Your Twilio trial number

# ======== CSV FILE PATHS ==========
ATTENDANCE_FILE = 'Attendance.csv'
INFO_FILE = 'student_info.csv'
BACKGROUND_IMAGE = 'background.png'  # optional

# ======== Get Attendance Data ========
def get_today_attendance():
    today = datetime.now().strftime("%Y-%m-%d")
    present, absent = 0, 0
    records = []

    if not os.path.isfile(ATTENDANCE_FILE):
        return present, absent, records

    with open(ATTENDANCE_FILE, 'r') as f:
        reader = csv.reader(f)
        next(reader)
        for row in reader:
            if len(row) >= 7 and row[0] == today:
                records.append(row)
                if row[6].strip().lower() == 'present':
                    present += 1
                elif row[6].strip().lower() == 'absent':
                    absent += 1
    return present, absent, records

# ======== Send Absent SMS ========
def send_absent_sms():
    absentees = set()
    today = datetime.now().strftime("%Y-%m-%d")

    try:
        with open(ATTENDANCE_FILE, 'r') as att_file:
            reader = csv.reader(att_file)
            next(reader)
            for row in reader:
                if len(row) >= 7 and row[0] == today and row[6].strip().lower() == "absent":
                    absentees.add(row[1])  # Student ID
    except:
        messagebox.showerror("Error", "Could not read Attendance file.")
        return

    if not absentees:
        messagebox.showinfo("Info", "No absentees to send SMS.")
        return

    sent = 0
    client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

    try:
        with open(INFO_FILE, 'r') as info_file:
            reader = csv.reader(info_file)
            next(reader)
            for row in reader:
                if row[0] in absentees:
                    name = row[1]
                    phone = row[5]
                    message = f"Your ward {name} ({row[0]}) was absent today."
                    client.messages.create(
                        body=message,
                        from_=TWILIO_PHONE_NUMBER,
                        to=phone
                    )
                    sent += 1
    except:
        messagebox.showerror("Error", "Could not send SMS. Check Twilio settings.")
        return

    messagebox.showinfo("Success", f"Absent messages sent to {sent} students.")

# ======== Export to CSV ========
def export_to_csv(records):
    file = filedialog.asksaveasfilename(defaultextension=".csv")
    if not file:
        return
    with open(file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Student_ID", "Name", "Subject", "Branch", "Year", "Status"])
        for row in records:
            writer.writerow(row)
    messagebox.showinfo("Exported", f"Attendance exported to:\n{file}")

# ======== Admin Dashboard GUI ========
def load_dashboard():
    present, absent, records = get_today_attendance()
    window = tk.Toplevel()
    window.title("Admin Dashboard")
    window.geometry("1000x650")

    # Optional background
    try:
        bg = Image.open(BACKGROUND_IMAGE)
        bg = bg.resize((1000, 650))
        bg_img = ImageTk.PhotoImage(bg)
        canvas = tk.Canvas(window, width=1000, height=650)
        canvas.pack(fill="both", expand=True)
        canvas.create_image(0, 0, image=bg_img, anchor="nw")
    except:
        canvas = tk.Canvas(window, width=1000, height=650, bg="#f5f5f5")
        canvas.pack(fill="both", expand=True)

    canvas.create_text(500, 30, text="📊 Admin Dashboard", font=("Arial", 22, "bold"), fill="navy")
    canvas.create_text(500, 60, text=f"Date: {datetime.now().strftime('%Y-%m-%d')}", font=("Arial", 13), fill="black")

    # Summary boxes
    canvas.create_rectangle(150, 90, 350, 150, fill="#a8f0a1", outline="")
    canvas.create_text(250, 120, text=f"✅ Present: {present}", font=("Arial", 14, "bold"))

    canvas.create_rectangle(650, 90, 850, 150, fill="#f8a3a3", outline="")
    canvas.create_text(750, 120, text=f"❌ Absent: {absent}", font=("Arial", 14, "bold"))

    # Table
    table_frame = tk.Frame(window)
    table_frame.place(x=100, y=170, width=800, height=200)

    table = ttk.Treeview(table_frame, columns=("ID", "Name", "Subject", "Branch", "Year", "Status"), show="headings")
    table.pack(fill="both", expand=True)

    for col in table["columns"]:
        table.heading(col, text=col)
        table.column(col, anchor="center")

    for row in records:
        table.insert("", "end", values=(row[1], row[2], row[3], row[4], row[5], row[6]))

    # Graph
    graph_frame = tk.Frame(window)
    graph_frame.place(x=250, y=400, width=500, height=220)

    fig, ax = plt.subplots(figsize=(4.5, 2.5))
    ax.bar(["Present", "Absent"], [present, absent], color=["green", "red"])
    ax.set_title("Today's Attendance", fontsize=12)
    ax.set_ylabel("Count")

    chart = FigureCanvasTkAgg(fig, master=graph_frame)
    chart.draw()
    chart.get_tk_widget().pack()

    # Buttons
    btn_frame = tk.Frame(window, bg="white")
    btn_frame.place(x=100, y=600, width=800)

    tk.Button(btn_frame, text="🔄 Refresh", command=lambda: [window.destroy(), load_dashboard()], width=15).grid(row=0, column=0, padx=10)
    tk.Button(btn_frame, text="📁 Export CSV", command=lambda: export_to_csv(records), width=15).grid(row=0, column=1, padx=10)
    tk.Button(btn_frame, text="📤 Send Absent SMS", command=send_absent_sms, width=20, bg="orange").grid(row=0, column=2, padx=10)

    window.mainloop()

# ======== Login Window ========
def login_screen():
    root = tk.Tk()
    root.title("Admin Login")
    root.geometry("350x200")
    root.config(bg="white")

    tk.Label(root, text="Admin Login", font=("Arial", 18, "bold"), bg="white").pack(pady=10)
    tk.Label(root, text="Username:", bg="white").pack()
    username = tk.Entry(root)
    username.pack()

    tk.Label(root, text="Password:", bg="white").pack()
    password = tk.Entry(root, show="*")
    password.pack()

    def verify_login():
        if username.get() == "admin" and password.get() == "admin123":
            root.destroy()
            load_dashboard()
        else:
            messagebox.showerror("Error", "Invalid username or password")

    tk.Button(root, text="Login", command=verify_login, width=15, bg="lightblue").pack(pady=10)

    root.mainloop()

if __name__ == "__main__":
    login_screen()
