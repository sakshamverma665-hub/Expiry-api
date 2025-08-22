from flask import Flask, request, jsonify
from datetime import datetime, timedelta
import sqlite3, uuid, requests

app = Flask(__name__)
DB_FILE = "keys.db"

# 🔹 Database setup
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS api_keys (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    api_key TEXT UNIQUE,
                    start_date TEXT,
                    status TEXT
                )''')
    conn.commit()
    conn.close()

init_db()

# 🔹 Check API key
def check_api_key(key):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT start_date, status FROM api_keys WHERE api_key=?", (key,))
    row = c.fetchone()

    if not row:
        conn.close()
        return False, "Invalid API key"

    start_date, status = row

    # First time use → activate key
    if start_date is None:
        start_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        c.execute("UPDATE api_keys SET start_date=?, status=? WHERE api_key=?",
                  (start_date, "active", key))
        conn.commit()
        conn.close()
        return True, "Key Activated (Valid for 30 days)"

    else:
        start_date = datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
        expiry_date = start_date + timedelta(days=30)

        if status == "expired":
            conn.close()
            return False, "Key Expired"

        if datetime.now() > expiry_date:
            c.execute("UPDATE api_keys SET status=? WHERE api_key=?", ("expired", key))
            conn.commit()
            conn.close()
            return False, "Key Expired"

    conn.close()
    return True, "Valid Key"

# 🔹 Proxy API (your original API with expiry system)
@app.route("/get")
def get_data():
    key = request.args.get("key")
    num = request.args.get("num")

    valid, msg = check_api_key(key)
    if not valid:
        return jsonify({"error": msg}), 403

    # Call your original API
    try:
        url = f"https://sakshamxosintapi.onrender.com/get?num={num}"
        resp = requests.get(url, timeout=10)
        data = resp.json()
    except Exception as e:
        return jsonify({"error": "Upstream API Error", "details": str(e)}), 500

    return jsonify({"success": True, "data": data})

# 🔹 Key generator (always 30 days)
@app.route("/genkey")
def generate_key():
    new_key = str(uuid.uuid4())

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO api_keys (api_key, start_date, status) VALUES (?, ?, ?)",
              (new_key, None, "unused"))
    conn.commit()
    conn.close()

    return jsonify({"new_key": new_key, "validity": "30 days"})

@app.route("/")
def home():
    return "✅ API with 30 Days Key Expiry System is Running!"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)