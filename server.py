from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
import csv
import html
import io
import json
import sqlite3


BASE_DIR = Path(__file__).resolve().parent
DATABASE_FILE = BASE_DIR / "client_leads.db"
HOST = "127.0.0.1"
PORT = 8080


def connect_database():
    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row
    return connection


def create_table():
    with connect_database() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT,
                business TEXT,
                service TEXT NOT NULL,
                budget TEXT NOT NULL,
                timeline TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def clean_text(data, key):
    return str(data.get(key, "")).strip()


def validate_lead(data):
    required_fields = ["name", "email", "service", "budget", "timeline", "message"]
    missing = [field for field in required_fields if not clean_text(data, field)]

    if missing:
        return f"Missing required field: {', '.join(missing)}"

    if "@" not in clean_text(data, "email"):
        return "Please enter a valid email address."

    return None


def save_lead(data):
    with connect_database() as connection:
        cursor = connection.execute(
            """
            INSERT INTO leads
            (name, email, phone, business, service, budget, timeline, message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean_text(data, "name"),
                clean_text(data, "email"),
                clean_text(data, "phone"),
                clean_text(data, "business"),
                clean_text(data, "service"),
                clean_text(data, "budget"),
                clean_text(data, "timeline"),
                clean_text(data, "message"),
            )
        )

        return cursor.lastrowid


def get_leads():
    with connect_database() as connection:
        rows = connection.execute("""
            SELECT id, name, email, phone, business, service, budget, timeline, message, created_at
            FROM leads
            ORDER BY id DESC
        """).fetchall()

    return [dict(row) for row in rows]


class PortfolioHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def address_string(self):
        return self.client_address[0]

    def send_json(self, status_code, payload):
        response = json.dumps(payload, indent=2).encode("utf-8")

        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(response)

    def do_POST(self):
        parsed_url = urlparse(self.path)

        if parsed_url.path != "/api/leads":
            self.send_error(404)
            return

        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8")

        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self.send_json(400, {"error": "Invalid form data."})
            return

        error = validate_lead(data)

        if error:
            self.send_json(400, {"error": error})
            return

        lead_id = save_lead(data)
        self.send_json(201, {"message": "Lead saved successfully.", "id": lead_id})

    def do_GET(self):
        parsed_url = urlparse(self.path)

        if parsed_url.path == "/api/leads":
            self.send_json(200, get_leads())
            return

        if parsed_url.path == "/admin":
            self.render_admin_page()
            return

        if parsed_url.path == "/export.csv":
            self.render_csv()
            return

        super().do_GET()

    def render_admin_page(self):
        leads = get_leads()

        rows = ""
        for lead in leads:
            rows += f"""
                <tr>
                    <td>{lead["id"]}</td>
                    <td>{html.escape(lead["name"])}</td>
                    <td>{html.escape(lead["email"])}</td>
                    <td>{html.escape(lead["phone"] or "")}</td>
                    <td>{html.escape(lead["business"] or "")}</td>
                    <td>{html.escape(lead["service"])}</td>
                    <td>{html.escape(lead["budget"])}</td>
                    <td>{html.escape(lead["timeline"])}</td>
                    <td>{html.escape(lead["message"])}</td>
                    <td>{lead["created_at"]}</td>
                </tr>
            """

        empty_state = ""
        if not rows:
            empty_state = "<p>No client inquiries yet. Submit the form once and refresh this page.</p>"

        page = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Client Inquiries | Sanjay Web Studio</title>
                <link rel="stylesheet" href="styles.css">
            </head>
            <body>
                <main class="admin-page">
                    <div class="admin-top">
                        <div>
                            <p class="eyebrow">Database</p>
                            <h1>Client Inquiries</h1>
                            <p>Every submitted portfolio lead is stored in SQLite.</p>
                        </div>
                        <div class="hero-actions">
                            <a class="button ghost-button" href="/">Back to Website</a>
                            <a class="button primary-button" href="/export.csv">Export CSV</a>
                        </div>
                    </div>
                    {empty_state}
                    <div class="table-wrap">
                        <table>
                            <tr>
                                <th>ID</th>
                                <th>Name</th>
                                <th>Email</th>
                                <th>Phone</th>
                                <th>Business</th>
                                <th>Service</th>
                                <th>Budget</th>
                                <th>Timeline</th>
                                <th>Message</th>
                                <th>Date</th>
                            </tr>
                            {rows}
                        </table>
                    </div>
                </main>
            </body>
            </html>
        """.encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(page)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(page)

    def render_csv(self):
        leads = get_leads()
        output = io.StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "id", "name", "email", "phone", "business", "service",
                "budget", "timeline", "message", "created_at"
            ]
        )
        writer.writeheader()
        writer.writerows(leads)

        response = output.getvalue().encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/csv")
        self.send_header("Content-Disposition", "attachment; filename=client-leads.csv")
        self.send_header("Content-Length", str(len(response)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(response)


if __name__ == "__main__":
    create_table()

    server = ThreadingHTTPServer((HOST, PORT), PortfolioHandler)
    print(f"Sanjay Web Studio is running at http://{HOST}:{PORT}")
    print(f"View client inquiries at http://{HOST}:{PORT}/admin")
    server.serve_forever()
