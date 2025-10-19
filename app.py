from flask import Flask, render_template, request, redirect, url_for, flash, send_file,session
import subprocess
import csv
import os
from collections import defaultdict
from datetime import datetime
from sms_utils import send_sms
from flask import Flask, render_template
import pandas as pd


app = Flask(__name__)
app.secret_key = 'secure_key_here'

ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = 'admin123'

ATTENDANCE_FILE = 'Attendance.csv'
STUDENT_INFO_FILE = 'student_info.csv'
ATTENDANCE_CSV = 'Attendance.csv'
JUSTIFICATION_FILE = 'justifications.csv'

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        role = request.form.get('role')
        username = request.form.get('username').strip()
        password = request.form.get('password').strip()

        if role == 'admin':
            if username == 'admin' and password == 'admin123':
                session['admin'] = True
                return redirect(url_for('admin_dashboard'))
            else:
                flash("Invalid admin credentials.", "danger")

        elif role == 'student':
            with open('student_info.csv', 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row['ID'].strip() == username and password == 'student123':
                        session['student_id'] = username
                        return redirect(url_for('student_dashboard'))
            flash("Invalid student credentials.", "danger")

    return render_template('login.html')

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for('login'))




@app.route('/admin')
def admin_dashboard():
    return render_template('admin.html', show_menu=True)

@app.route('/export', methods=['POST'])
def export_attendance():
    if os.path.exists(ATTENDANCE_FILE):
        return send_file(ATTENDANCE_FILE, as_attachment=True)
    else:
        flash("Attendance file not found.", "warning")
        return redirect(url_for('admin_dashboard'))

@app.route('/view')
def view_attendance():
    query_date = datetime.now().strftime('%Y-%m-%d')
    selected_subject = request.args.get('subject', '')
    seen_subjects = set()
    data = []
    filtered = []

    if os.path.exists(ATTENDANCE_CSV):
        with open(ATTENDANCE_CSV, 'r') as f:
            reader = csv.reader(f)
            data = list(reader)
            if len(data) > 1:
                header = data[0]
                filtered = [header]
                for row in data[1:]:
                    if len(row) < 6:
                        continue  # Skip malformed rows
                    if row[5] == query_date:
                        seen_subjects.add(row[4])
                        if not selected_subject or row[4] == selected_subject:
                            filtered.append(row)

    return render_template('view.html',
                           data=filtered if filtered else data,
                           query_date=query_date,
                           seen_subjects=sorted(seen_subjects),
                           current_subject=selected_subject)

@app.route('/weekly')
def weekly_attendance():
    if not os.path.exists(ATTENDANCE_FILE):
        flash("Attendance file not found.", "warning")
        return redirect(url_for('admin_dashboard'))

    try:
        df = pd.read_csv(ATTENDANCE_FILE)
    except pd.errors.ParserError:
        flash("Attendance file is corrupted or improperly formatted.", "danger")
        return redirect(url_for('admin_dashboard'))

    if df.empty or 'Date' not in df.columns or 'ID' not in df.columns or 'Name' not in df.columns:
        flash("Required columns missing in attendance file.", "danger")
        return redirect(url_for('admin_dashboard'))

    df = df.dropna(subset=['Date', 'ID', 'Name'])

    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
    df = df.dropna(subset=['Date'])

    df['Week'] = df['Date'].dt.strftime('%Y-W%U')

    summary = defaultdict(lambda: defaultdict(int))
    for _, row in df.iterrows():
        student_id = str(row['ID'])
        name = str(row['Name'])
        week = row['Week']
        summary[(student_id, name)][week] += 1

    result = []
    for (student_id, name), weeks in summary.items():
        for week, count in weeks.items():
            result.append({
                'ID': student_id,
                'Name': name,
                'Week': week,
                'DaysPresent': count
            })

    result.sort(key=lambda x: (x['ID'], x['Week']))  # optional sort

    return render_template('weekly.html', data=result)

@app.route('/monthly', methods=['GET', 'POST'])
def monthly():
    try:
        df = pd.read_csv('Attendance.csv')
    except pd.errors.ParserError:
        flash("Attendance file is corrupted or unreadable.", "danger")
        return redirect(url_for('admin_dashboard'))

    if 'Date' not in df.columns or 'Subject' not in df.columns:
        flash("Required columns (Date, Subject) are missing.", "danger")
        return redirect(url_for('admin_dashboard'))

    df = df.dropna(subset=['Date', 'Subject'])
    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
    df = df.dropna(subset=['Date'])
    df['Month'] = df['Date'].dt.strftime('%B')

    selected_month = None
    selected_subject = None
    display_data = []

    months = ["January", "February", "March", "April", "May", "June",
              "July", "August", "September", "October", "November", "December"]

    subjects = sorted(df['Subject'].dropna().unique().tolist())

    if request.method == 'POST':
        selected_month = request.form['month']
        selected_subject = request.form['subject']

        # Filter by month & subject
        filtered = df[
            (df['Month'] == selected_month) & (df['Subject'] == selected_subject)
        ]

        # Group by Name and count 'Present' entries
        present_counts = (
            filtered[filtered['Status'].str.lower() == 'present']
            .groupby('Name')
            .size()
            .to_dict()
        )

        # Collect rows for display
        for _, row in filtered.iterrows():
            display_data.append({
                'Name': row['Name'],
                'Month': row['Month'],
                'DaysPresent': present_counts.get(row['Name'], 0),
                'Subject': row['Subject'],
                'Branch': row['Branch'],
                'Year': row['Year'],
                'Date': row['Date'].strftime('%Y-%m-%d'),
                'Status': row['Status']
            })

    return render_template(
        'monthly.html',
        data=display_data,
        months=months,
        subjects=subjects,
        selected_month=selected_month,
        selected_subject=selected_subject
    )


@app.route('/show_absentees', methods=['GET', 'POST'])
def show_absentees():
    selected_date = request.form.get('date') or datetime.now().strftime('%Y-%m-%d')
    selected_subject = request.form.get('subject') or ''
    absentees = []

    # Load phone numbers from student_info.csv
    phone_book = {}
    if os.path.exists(STUDENT_INFO_FILE):
        with open(STUDENT_INFO_FILE, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                phone_book[row['ID']] = row.get('Phone', '')

    # Load attendance marked as 'Absent' on selected date
    subject_set = set()
    if os.path.exists(ATTENDANCE_FILE):
        with open(ATTENDANCE_FILE, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['Date'] == selected_date and row['Status'].strip().lower() == 'absent':
                    subject_set.add(row['Subject'])
                    if selected_subject and row['Subject'] != selected_subject:
                        continue
                    absentees.append({
                        'ID': row['ID'],
                        'Name': row['Name'],
                        'Subject': row['Subject'],
                        'Branch': row['Branch'],
                        'Year': row['Year'],
                        'Phone': phone_book.get(row['ID'], 'N/A')
                    })

    return render_template('send_sms_view.html',
                           absentees=absentees,
                           selected_date=selected_date,
                           selected_subject=selected_subject,
                           all_subjects=sorted(subject_set))

@app.route('/download_absentees', methods=['POST'])
def download_absentees():
    selected_date = request.form.get('date')
    filtered = []

    if os.path.exists(ATTENDANCE_FILE):
        df = pd.read_csv(ATTENDANCE_FILE)
        filtered = df[(df['Date'] == selected_date) & (df['Status'].str.lower() == 'absent')]

    if not filtered.empty:
        output_path = f"absentees_{selected_date}.xlsx"
        filtered.to_excel(output_path, index=False)
        return send_file(output_path, as_attachment=True)

    return "No data found.", 404

@app.route('/confirm_send_sms', methods=['POST'])
def confirm_send_sms():
    selected_date = request.form.get('date') or datetime.now().strftime('%Y-%m-%d')
    sms_count = 0
    failed_list = []
    absent_ids = set()

    # Read absentees from Attendance.csv for selected_date
    if os.path.exists(ATTENDANCE_FILE):
        with open(ATTENDANCE_FILE, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['Date'] == selected_date and row['Status'].strip().lower() == 'absent':
                    absent_ids.add(row['ID'])

    # Send SMS to matching IDs
    if os.path.exists(STUDENT_INFO_FILE):
        with open(STUDENT_INFO_FILE, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['ID'] in absent_ids:
                    name = row['Name']
                    phone = row['Phone']
                    if not phone.startswith('+91'):
                        phone = '+91' + phone[-10:]
                    message = f"Dear Parent, your child {name} was absent on {selected_date}."
                    if send_sms(phone, message):
                        sms_count += 1
                    else:
                        failed_list.append((name, phone))

    return render_template('sms_sent_success.html', count=sms_count, failed=failed_list)

@app.route('/date_range', methods=['GET', 'POST'])
def date_range():
    try:
        df = pd.read_csv('Attendance.csv')
    except pd.errors.ParserError:
        flash("Attendance file is corrupted or unreadable.", "danger")
        return redirect(url_for('admin_dashboard'))

    # Clean and format data
    df = df.dropna(subset=['Date', 'Subject'])
    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
    df = df.dropna(subset=['Date'])

    subjects = sorted(df['Subject'].dropna().unique().tolist())

    # Default values
    filtered_data = []
    from_date = ''
    to_date = ''
    selected_subject = ''
    present_count = 0
    absent_count = 0

    if request.method == 'POST':
        from_date = request.form.get('from_date', '').strip()
        to_date = request.form.get('to_date', '').strip()
        selected_subject = request.form.get('subject', '').strip()

        try:
            from_dt = datetime.strptime(from_date, '%Y-%m-%d')
            to_dt = datetime.strptime(to_date, '%Y-%m-%d')

            # Filter date range
            filtered = df[(df['Date'] >= from_dt) & (df['Date'] <= to_dt)]

            # Filter by subject
            if selected_subject:
                filtered = filtered[filtered['Subject'].str.strip().str.lower() == selected_subject.lower()]

            # Count days present/absent
            present_count = filtered[filtered['Status'].str.lower() == 'present'].shape[0]
            absent_count = filtered[filtered['Status'].str.lower() == 'absent'].shape[0]

            # Convert to dict for template
            filtered_data = filtered.to_dict(orient='records')

        except ValueError:
            flash("Invalid date format provided.", "warning")

    return render_template(
        'date_range.html',
        data=filtered_data,
        from_date=from_date,
        to_date=to_date,
        selected_subject=selected_subject,
        subjects=subjects,
        present_count=present_count,
        absent_count=absent_count
    )

@app.route('/export_date_range', methods=['POST'])
def export_date_range():
    from_date = request.form.get('from_date', '').strip()
    to_date = request.form.get('to_date', '').strip()
    subject = request.form.get('subject', '').strip()

    try:
        df = pd.read_csv('Attendance.csv')
        df = df.dropna(subset=['Date', 'Subject'])
        df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
        df = df.dropna(subset=['Date'])

        from_dt = datetime.strptime(from_date, '%Y-%m-%d')
        to_dt = datetime.strptime(to_date, '%Y-%m-%d')

        filtered = df[(df['Date'] >= from_dt) & (df['Date'] <= to_dt)]

        if subject:
            filtered = filtered[filtered['Subject'].str.strip().str.lower() == subject.lower()]

        # Create filename and export directory
        filename = f"Attendance_{from_date}_to_{to_date}.xlsx"
        filepath = os.path.join("exports", filename)
        os.makedirs("exports", exist_ok=True)

        # Save Excel
        filtered.to_excel(filepath, index=False)

        return send_file(filepath, as_attachment=True)

    except Exception as e:
        flash(f"Error exporting data: {e}", "danger")
        return redirect(url_for('date_range'))


@app.route('/attendance_charts')
def attendance_charts():
    import pandas as pd

    try:
        df = pd.read_csv('Attendance.csv')
    except Exception as e:
        flash("Error reading Attendance.csv", "danger")
        return redirect(url_for('admin_dashboard'))

    # Check required columns
    if not {'Date', 'Status', 'Subject'}.issubset(df.columns):
        flash("Missing columns in attendance data.", "danger")
        return redirect(url_for('admin_dashboard'))

    # Clean and normalize
    df = df.dropna(subset=['Date', 'Status', 'Subject'])
    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
    df = df.dropna(subset=['Date'])
    df['Status'] = df['Status'].str.lower().str.strip()

    # Total Present and Absent
    total_present = int(df[df['Status'] == 'present'].shape[0])
    total_absent = int(df[df['Status'] == 'absent'].shape[0])

    # Monthly trend (Jan–Dec)
    df['Month'] = df['Date'].dt.strftime('%B')
    month_order = ['January','February','March','April','May','June',
                   'July','August','September','October','November','December']
    df_month = df[df['Status'] == 'present'].groupby('Month').size()
    monthly_values = [int(df_month.get(month, 0)) for month in month_order]

    # Rename "NotSelected" to Absent Students
    df['Subject'] = df['Subject'].replace({'NotSelected': '❌ Absent Students'})

    # Subject-wise Attendance Summary
    grouped = df.groupby(['Subject', 'Status']).size().unstack(fill_value=0).reset_index()
    subject_labels = grouped['Subject'].tolist()
    subject_present = [int(x) for x in grouped.get('present', pd.Series([0]*len(grouped)))]
    subject_absent = [int(x) for x in grouped.get('absent', pd.Series([0]*len(grouped)))]

    return render_template(
        'attendance_charts.html',
        total_present=total_present,
        total_absent=total_absent,
        month_labels=month_order,
        monthly_values=monthly_values,
        subject_labels=subject_labels,
        subject_present=subject_present,
        subject_absent=subject_absent
    )

@app.route('/export_attendance_csv')
def export_attendance_csv():
    from flask import send_file
    return send_file('Attendance.csv', as_attachment=True)



# Route to display all submitted justifications to admin
@app.route('/admin/justifications')
def admin_justifications():
    justifications = []
    with open('justifications.csv', 'r') as f:
        reader = csv.reader(f)
        justifications = [row for row in reader if row and len(row) == 6]
    return render_template('admin_justifications.html', justifications=justifications)


# Helper function to update justification status
def update_justification_status(index, status):
    justifications = []
    if os.path.exists(JUSTIFICATION_FILE):
        with open(JUSTIFICATION_FILE, 'r') as f:
            reader = csv.DictReader(f)
            justifications = list(reader)

    if 0 <= index < len(justifications):
        justifications[index]['Status'] = status
        with open(JUSTIFICATION_FILE, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=justifications[0].keys())
            writer.writeheader()
            writer.writerows(justifications)


@app.route('/approve_justification/<int:index>', methods=['POST'])
def approve_justification(index):
    csv_file = 'justifications.csv'
    with open(csv_file, 'r', newline='') as f:
        reader = csv.reader(f)
        rows = list(reader)

    if index + 1 < len(rows) and len(rows[index + 1]) >= 6:
        rows[index + 1][5] = 'Approved'

        with open(csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerows(rows)

    return redirect(url_for('admin_justifications'))


@app.route('/reject_justification/<int:index>', methods=['POST'])
def reject_justification(index):
    csv_file = 'justifications.csv'
    with open(csv_file, 'r', newline='') as f:
        reader = csv.reader(f)
        rows = list(reader)

    if index + 1 < len(rows) and len(rows[index + 1]) >= 6:
        rows[index + 1][5] = 'Rejected'

        with open(csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerows(rows)

    return redirect(url_for('admin_justifications'))

#student login page


@app.route('/student/dashboard')
def student_dashboard():
    student_id = session.get('student_id')
    if not student_id:
        flash("Session expired. Please log in again.", "danger")
        return redirect(url_for('login'))

    # Get student info
    student_info = None
    with open('student_info.csv', 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['ID'].strip() == student_id:
                student_info = row
                break

    if not student_info:
        flash("Student not found!", "danger")
        return redirect(url_for('login'))

    # Read attendance data
    attendance_data = []
    try:
        with open('Attendance.csv', 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['ID'].strip() == student_id:
                    attendance_data.append(row)
    except FileNotFoundError:
        flash("Attendance file not found!", "danger")

    # Calculate stats
    present_days = sum(1 for row in attendance_data if row['Status'].lower() == 'present')
    absent_days = sum(1 for row in attendance_data if row['Status'].lower() == 'absent')
    total_days = present_days + absent_days
    percentage = round((present_days / total_days) * 100, 2) if total_days > 0 else 0

    stats = {
        'present': present_days,
        'absent': absent_days,
        'percentage': percentage
    }

    return render_template('student_dashboard.html', student=student_info, stats=stats)

@app.route('/student/attendance')
def student_attendance():
    student_id = session.get('student_id')
    if not student_id:
        flash("Session expired. Please log in again.", "danger")
        return redirect(url_for('login'))

    with open('student_info.csv', 'r') as f:
        reader = csv.DictReader(f)
        student_info = next((row for row in reader if row['ID'].strip() == student_id), None)

    if not student_info:
        flash("Student not found!", "danger")
        return redirect(url_for('login'))


    subject_data = {}
    try:
        with open('Attendance.csv', 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['ID'].strip() == student_id:
                    subject = row['Subject']
                    status = row['Status'].strip().lower()
                    if subject not in subject_data:
                        subject_data[subject] = {'Present': 0, 'Absent': 0}
                    if status == 'present':
                        subject_data[subject]['Present'] += 1
                    elif status == 'absent':
                        subject_data[subject]['Absent'] += 1
    except FileNotFoundError:
        flash("Attendance file not found!", "danger")
        return redirect(url_for('student_dashboard'))


    subject_summary = []
    total_present = total_absent = 0

    for subject, counts in subject_data.items():
        pres = counts['Present']
        absn = counts['Absent']
        perc = round((pres / (pres + absn)) * 100, 2) if (pres + absn) > 0 else 0
        subject_summary.append({
            'Subject': subject,
            'Present': pres,
            'Absent': absn,
            'Percentage': perc
        })
        total_present += pres
        total_absent += absn

    total_all = total_present + total_absent
    overall_percentage = round((total_present / total_all) * 100, 2) if total_all > 0 else 0

    return render_template('student_attendance.html',
                           student=student_info,
                           subject_summary=subject_summary,
                           total_present=total_present,
                           total_absent=total_absent,
                           percentage=overall_percentage)


@app.route('/student/chart')
def student_chart():
    student_id = session.get('student_id')
    if not student_id:
        flash("Session expired. Please log in again.", "danger")
        return redirect(url_for('login'))


    attendance_data = []
    with open('Attendance.csv', 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['ID'].strip() == student_id:
                attendance_data.append(row)

    subject_stats = {}
    total_present = 0
    total_absent = 0

    for row in attendance_data:
        subj = row['Subject']
        status = row['Status'].lower()
        if subj not in subject_stats:
            subject_stats[subj] = {'present': 0, 'absent': 0}
        if status == 'present':
            subject_stats[subj]['present'] += 1
            total_present += 1
        elif status == 'absent':
            subject_stats[subj]['absent'] += 1
            total_absent += 1

    labels = list(subject_stats.keys())
    present_data = [subject_stats[subj]['present'] for subj in labels]
    absent_data = [subject_stats[subj]['absent'] for subj in labels]

    return render_template(
        'student_chart.html',   # ✅ this must match the filename in /templates
        labels=labels,
        present_data=present_data,
        absent_data=absent_data,
        total_present=total_present,
        total_absent=total_absent
    )


@app.route('/student/download', methods=['GET', 'POST'])
def student_download():
    student_id = session.get('student_id')
    if not student_id:
        flash("Session expired. Please log in again.", "danger")
        return redirect(url_for('login'))

    output_file = f"{student_id}_attendance_report.csv"

    try:
        with open('Attendance.csv', 'r') as src, open(output_file, 'w', newline='') as out:
            reader = csv.DictReader(src)
            writer = csv.DictWriter(out, fieldnames=reader.fieldnames)
            writer.writeheader()
            for row in reader:
                if row['ID'].strip() == student_id:
                    writer.writerow(row)
        return send_file(output_file, as_attachment=True)
    except FileNotFoundError:
        flash("Attendance file not found.", "danger")
        return redirect(url_for('student_dashboard'))


@app.route('/submit_justification', methods=['GET', 'POST'])
def submit_justification():
    student_id = session.get('student_id')
    if not student_id:
        flash("Session expired. Please login again.", "danger")
        return redirect(url_for('login'))


    student_name = None
    with open('student_info.csv', 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['ID'].strip() == student_id:
                student_name = row['Name']
                break

    if request.method == 'POST':
        date = request.form['date']
        subject = request.form['subject']
        reason = request.form['reason']
        status = 'Pending'  # ✅ Add this

        # ✅ Save to CSV including the status
        with open('justifications.csv', 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([student_id, student_name, date, subject, reason, status])

        flash("Justification submitted successfully!", "success")
        return redirect(url_for('student_dashboard'))

    return render_template('justification_form.html')

@app.route('/view_justifications')
def view_justifications():
    student_id = session.get('student_id')
    if not student_id:
        flash("Session expired. Please log in again.", "danger")
        return redirect(url_for('login'))

    justifications = []
    try:
        with open('justifications.csv', 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['ID'].strip() == student_id:
                    justifications.append(row)
    except FileNotFoundError:
        flash("No justification data found.", "info")

    return render_template('justification_history.html', justifications=justifications)

if __name__ == '__main__':
    app.run(debug=True)