import sqlite3

conn = sqlite3.connect('users.db')
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    role TEXT NOT NULL
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

users = [
    (1, 'admin123', 'adminpass', 'Admin'),
    (101, 'sahana', 'sahana123', 'Student')
]

for user in users:
    try:
        cursor.execute("INSERT INTO users (id, username, password, role) VALUES (?, ?, ?, ?)", user)
    except sqlite3.IntegrityError:
        print(f"User {user[1]} already exists.")

conn.commit()
conn.close()

print("✅ users.db created with admin and student accounts.")
