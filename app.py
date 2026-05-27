import os
import time
import psycopg2
from flask import Flask, jsonify, request

app = Flask(__name__)

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME", "labdb"),
        user=os.getenv("DB_USER", "labuser"),
        password=os.getenv("DB_PASSWORD", "labpassword"),
    )

def wait_for_database():
    attempts = 10
    for attempt in range(1, attempts + 1):
        try:
            connection = get_db_connection()
            connection.close()
            print("Database is ready.")
            return
        except Exception as error:
            print(f"Waiting for database... attempt {attempt}/{attempts}")
            print(error)
            time.sleep(2)
    raise RuntimeError("Database connection failed.")

def initialize_database():
    connection = get_db_connection()
    cursor = connection.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS visits (
            id SERIAL PRIMARY KEY,
            client_ip TEXT,
            user_agent TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    connection.commit()
    cursor.close()
    connection.close()

@app.route("/")
def home():
    return """
    <h1>Docker Flask PostgreSQL Lab</h1>
    <p>Flask application is running inside a Docker container.</p>
    <p>Open <a href="/visits">/visits</a> to insert and display visits.</p>
    <p>Open <a href="/health">/health</a> to check application health.</p>
    <p>Open <a href="/visits/count">/visits/count</a> to see total visits count.</p>
    """

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/visits")
def visits():
    connection = get_db_connection()
    cursor = connection.cursor()
    client_ip = request.headers.get("X-Forwarded-For", request.remote_addr)
    user_agent = request.headers.get("User-Agent", "unknown")
    cursor.execute("""
        INSERT INTO visits (client_ip, user_agent)
        VALUES (%s, %s)
        RETURNING id, created_at;
    """, (client_ip, user_agent))
    new_visit = cursor.fetchone()
    cursor.execute("""
        SELECT id, client_ip, user_agent, created_at
        FROM visits
        ORDER BY id DESC
        LIMIT 10;
    """)
    rows = cursor.fetchall()
    connection.commit()
    cursor.close()
    connection.close()
    return jsonify({
        "status": "success",
        "new_visit_id": new_visit[0],
        "new_visit_created_at": str(new_visit[1]),
        "latest_visits": [
            {
                "id": row[0],
                "client_ip": row[1],
                "user_agent": row[2],
                "created_at": str(row[3]),
            }
            for row in rows
        ],
    })

@app.route("/visits/count")
def visit_count():
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM visits")
        count = cursor.fetchone()[0]
        cursor.close()
        connection.close()
        return jsonify({"total_visits": count})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    wait_for_database()
    initialize_database()
    app.run(host="0.0.0.0", port=8000)
