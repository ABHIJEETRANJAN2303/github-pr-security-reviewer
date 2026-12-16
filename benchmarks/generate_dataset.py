
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "dataset"
VULNERABLE = DATASET / "vulnerable"
SAFE = DATASET / "safe"
MANIFEST = DATASET / "ground_truth.json"

CATEGORIES = {
    "SQL_INJECTION": {
        "vulnerable": [
            '''import sqlite3

def get_user(user_id):
    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    query = f"SELECT * FROM users WHERE id = {user_id}"  # VULNERABLE
    cursor.execute(query)
    return cursor.fetchall()
''',
            '''def search_products(name, connection):
    query = "SELECT * FROM products WHERE name = '%s'" % name  # VULNERABLE
    return connection.execute(query).fetchall()
''',
            '''def authenticate(username, db):
    sql = "SELECT * FROM accounts WHERE username = '" + username + "'"  # VULNERABLE
    return db.execute(sql).fetchone()
''',
            '''def find_order(order_id, cursor):
    statement = "SELECT * FROM orders WHERE id = {}".format(order_id)  # VULNERABLE
    cursor.execute(statement)
    return cursor.fetchone()
''',
            '''def get_employee(name, cursor):
    sql = f"SELECT salary FROM employees WHERE name='{name}'"  # VULNERABLE
    cursor.execute(sql)
    return cursor.fetchone()
''',
            '''def delete_user(user_id, db):
    query = "DELETE FROM users WHERE id = %s" % user_id  # VULNERABLE
    db.execute(query)
''',
            '''def lookup_email(email, cursor):
    query = "SELECT * FROM users WHERE email = '%s'" % email  # VULNERABLE
    cursor.execute(query)
''',
            '''def get_invoice(invoice_id, db):
    sql = "SELECT * FROM invoices WHERE id=" + str(invoice_id)  # VULNERABLE
    return db.execute(sql).fetchone()
''',
            '''def search_customer(term, cursor):
    query = f"SELECT * FROM customers WHERE name LIKE '%{term}%'"  # VULNERABLE
    cursor.execute(query)
''',
            '''def check_coupon(code, db):
    query = "SELECT * FROM coupons WHERE code = '%s'" % code  # VULNERABLE
    return db.execute(query).fetchone()
'''
        ],
        "safe": [
            '''def get_user(user_id, cursor):
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    return cursor.fetchone()
''',
            '''def search_products(name, connection):
    return connection.execute(
        "SELECT * FROM products WHERE name = ?",
        (name,)
    ).fetchall()
''',
            '''def authenticate(username, db):
    return db.execute(
        "SELECT * FROM accounts WHERE username = ?",
        (username,)
    ).fetchone()
''',
            '''def find_order(order_id, cursor):
    cursor.execute("SELECT * FROM orders WHERE id = %s", (order_id,))
    return cursor.fetchone()
''',
            '''def get_employee(name, cursor):
    cursor.execute("SELECT salary FROM employees WHERE name = ?", (name,))
    return cursor.fetchone()
''',
            '''def delete_user(user_id, db):
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
''',
            '''def lookup_email(email, cursor):
    cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
    return cursor.fetchone()
'''
        ]
    },

    "XSS": {
        "vulnerable": [
            '''from flask import Flask, request
from markupsafe import Markup

app = Flask(__name__)

@app.route("/hello")
def hello():
    name = request.args.get("name", "")
    return Markup("<h1>" + name + "</h1>")  # VULNERABLE
''',
            '''from flask import request, Response
from markupsafe import Markup

def profile():
    bio = request.args.get("bio", "")
    return Response(str(Markup(bio)))  # VULNERABLE
''',
            '''from flask import request
from markupsafe import Markup

def comment():
    text = request.form.get("comment", "")
    return Markup("<p>" + text + "</p>")  # VULNERABLE
''',
            '''from flask import request
from markupsafe import Markup

def search_page():
    term = request.args.get("q", "")
    return Markup("<div>" + term + "</div>")  # VULNERABLE
''',
            '''from flask import request
from markupsafe import Markup

def greeting():
    username = request.cookies.get("user", "")
    return Markup("<h2>Welcome " + username + "</h2>")  # VULNERABLE
''',
            '''from flask import request
from markupsafe import Markup

def message():
    content = request.form.get("message", "")
    return Markup(content)  # VULNERABLE
''',
            '''from flask import request
from markupsafe import Markup

def display_title():
    title = request.args.get("title", "")
    return Markup("<title>" + title + "</title>")  # VULNERABLE
''',
            '''from flask import request
from markupsafe import Markup

def status():
    status_text = request.args.get("status", "")
    return Markup("<span>" + status_text + "</span>")  # VULNERABLE
''',
            '''from flask import request
from markupsafe import Markup

def render_notice():
    notice = request.form.get("notice", "")
    return Markup("<div>" + notice + "</div>")  # VULNERABLE
''',
            '''from flask import request
from markupsafe import Markup

def show_result():
    result = request.args.get("result", "")
    return Markup("<section>" + result + "</section>")  # VULNERABLE
'''
        ],
        "safe": [
            '''from flask import request
from markupsafe import escape

def hello():
    name = request.args.get("name", "")
    return "<h1>" + str(escape(name)) + "</h1>"
''',
            '''from flask import request
from markupsafe import escape

def profile():
    bio = request.args.get("bio", "")
    return str(escape(bio))
''',
            '''from flask import request
from markupsafe import escape

def comment():
    text = request.form.get("comment", "")
    return "<p>" + str(escape(text)) + "</p>"
''',
            '''from flask import request
from markupsafe import escape

def search_page():
    term = request.args.get("q", "")
    return "<div>" + str(escape(term)) + "</div>"
''',
            '''from flask import request
from markupsafe import escape

def greeting():
    username = request.cookies.get("user", "")
    return "<h2>Welcome " + str(escape(username)) + "</h2>"
''',
            '''from flask import request
from markupsafe import escape

def message():
    content = request.form.get("message", "")
    return str(escape(content))
''',
            '''from flask import request
from markupsafe import escape

def display_title():
    title = request.args.get("title", "")
    return "<title>" + str(escape(title)) + "</title>"
'''
        ]
    },

    "COMMAND_INJECTION": {
        "vulnerable": [
            '''import subprocess

def ping(host):
    command = "ping -c 1 " + host
    return subprocess.run(command, shell=True)  # VULNERABLE
''',
            '''import os

def list_directory(path):
    return os.system("ls " + path)  # VULNERABLE
''',
            '''import subprocess

def lookup(domain):
    return subprocess.Popen("nslookup " + domain, shell=True)  # VULNERABLE
''',
            '''import os

def check_file(filename):
    return os.popen("file " + filename).read()  # VULNERABLE
''',
            '''import subprocess

def convert(filename):
    command = f"convert {filename} output.png"
    return subprocess.run(command, shell=True)  # VULNERABLE
''',
            '''import os

def archive(folder):
    return os.system("tar -czf backup.tar.gz " + folder)  # VULNERABLE
''',
            '''import subprocess

def traceroute(host):
    command = "traceroute " + host
    return subprocess.run(command, shell=True)  # VULNERABLE
''',
            '''import os

def grep_file(pattern):
    return os.popen("grep " + pattern + " data.txt").read()  # VULNERABLE
''',
            '''import subprocess

def get_metadata(path):
    return subprocess.run("exiftool " + path, shell=True)  # VULNERABLE
''',
            '''import os

def remove_temp(filename):
    return os.system("rm " + filename)  # VULNERABLE
'''
        ],
        "safe": [
            '''import subprocess

def ping(host):
    return subprocess.run(["ping", "-c", "1", host], check=True)
''',
            '''import subprocess

def list_directory(path):
    return subprocess.run(["ls", path], check=True, capture_output=True)
''',
            '''import subprocess

def lookup(domain):
    return subprocess.run(["nslookup", domain], check=True)
''',
            '''import subprocess

def check_file(filename):
    return subprocess.run(["file", filename], check=True, capture_output=True)
''',
            '''import subprocess

def convert(filename):
    return subprocess.run(["convert", filename, "output.png"], check=True)
''',
            '''import subprocess

def archive(folder):
    return subprocess.run(["tar", "-czf", "backup.tar.gz", folder], check=True)
''',
            '''import subprocess

def traceroute(host):
    return subprocess.run(["traceroute", host], check=True)
'''
        ]
    },

    "HARDCODED_SECRET": {
        "vulnerable": [
            '''API_KEY = "demo_api_key_1234567890abcdef"  # VULNERABLE

def get_client():
    return API_KEY
''',
            '''DATABASE_PASSWORD = "demo_password_123456"  # VULNERABLE

def connect():
    return DATABASE_PASSWORD
''',
            '''AWS_SECRET_ACCESS_KEY = "DEMOSECRETKEY1234567890"  # VULNERABLE

def get_secret():
    return AWS_SECRET_ACCESS_KEY
''',
            '''GITHUB_TOKEN = "ghp_123456789012345678901234567890123456"  # VULNERABLE

def authenticate():
    return GITHUB_TOKEN
''',
            '''SERVICE_API_KEY = "service_demo_key_1234567890"  # VULNERABLE

def call_service():
    return SERVICE_API_KEY
''',
            '''SECRET_TOKEN = "demo_secret_token_123456789"  # VULNERABLE

def get_token():
    return SECRET_TOKEN
''',
            '''SMTP_PASSWORD = "mail_demo_password_123456"  # VULNERABLE

def mail_config():
    return SMTP_PASSWORD
''',
            '''PAYMENT_API_KEY = "payment_demo_key_123456789"  # VULNERABLE

def payment_config():
    return PAYMENT_API_KEY
''',
            '''PRIVATE_CREDENTIAL = "demo_private_credential_12345"  # VULNERABLE

def load_credential():
    return PRIVATE_CREDENTIAL
''',
            '''ACCESS_TOKEN = "demo_access_token_123456789"  # VULNERABLE

def get_access_token():
    return ACCESS_TOKEN
'''
        ],
        "safe": [
            '''import os

API_KEY = os.environ.get("API_KEY")

def get_client():
    return API_KEY
''',
            '''import os

DATABASE_PASSWORD = os.environ["DATABASE_PASSWORD"]

def connect():
    return DATABASE_PASSWORD
''',
            '''import os

AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY")

def get_secret():
    return AWS_SECRET_ACCESS_KEY
''',
            '''import os

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")

def authenticate():
    return GITHUB_TOKEN
''',
            '''import os

SERVICE_API_KEY = os.environ.get("SERVICE_API_KEY")

def call_service():
    return SERVICE_API_KEY
''',
            '''import os

SECRET_TOKEN = os.environ.get("SECRET_TOKEN")

def get_token():
    return SECRET_TOKEN
''',
            '''import os

SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")

def mail_config():
    return SMTP_PASSWORD
'''
        ]
    },

    "PATH_TRAVERSAL": {
        "vulnerable": [
            '''def read_file(filename):
    with open("/var/data/" + filename, "r") as file:  # VULNERABLE
        return file.read()
''',
            '''from pathlib import Path

def load_document(name):
    path = Path("/srv/docs") / name
    return path.read_text()  # VULNERABLE
''',
            '''def download_file(user_path):
    return open("/uploads/" + user_path, "rb").read()  # VULNERABLE
''',
            '''from pathlib import Path

def read_config(filename):
    target = Path("configs") / filename
    return target.read_text()  # VULNERABLE
''',
            '''def serve_image(image_name):
    path = "/static/images/" + image_name
    return open(path, "rb").read()  # VULNERABLE
''',
            '''def get_backup(filename):
    path = "/backups/" + filename
    with open(path) as file:  # VULNERABLE
        return file.read()
''',
            '''from pathlib import Path

def load_template(template_name):
    target = Path("templates") / template_name
    return target.read_text()  # VULNERABLE
''',
            '''def export_report(filename):
    path = "/reports/" + filename
    return open(path, "rb").read()  # VULNERABLE
''',
            '''def read_attachment(name):
    path = "attachments/" + name
    return open(path, "rb").read()  # VULNERABLE
''',
            '''from pathlib import Path

def get_log(log_name):
    target = Path("/var/log/app") / log_name
    return target.read_text()  # VULNERABLE
'''
        ],
        "safe": [
            '''from pathlib import Path

BASE = Path("/var/data").resolve()

def read_file(filename):
    target = (BASE / filename).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_text()
''',
            '''from pathlib import Path

BASE = Path("/srv/docs").resolve()

def load_document(name):
    target = (BASE / name).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_text()
''',
            '''from pathlib import Path

BASE = Path("/uploads").resolve()

def download_file(name):
    target = (BASE / name).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_bytes()
''',
            '''from pathlib import Path

BASE = Path("configs").resolve()

def read_config(filename):
    target = (BASE / filename).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_text()
''',
            '''from pathlib import Path

BASE = Path("static/images").resolve()

def serve_image(name):
    target = (BASE / name).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_bytes()
''',
            '''from pathlib import Path

BASE = Path("/backups").resolve()

def get_backup(filename):
    target = (BASE / filename).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_text()
'''
        ]
    },

    "INSECURE_DESERIALIZATION": {
        "vulnerable": [
            '''import pickle

def load_data(serialized):
    return pickle.loads(serialized)  # VULNERABLE
''',
            '''import pickle

def restore_session(data):
    return pickle.loads(data)  # VULNERABLE
''',
            '''import pickle

def load_cache(blob):
    return pickle.loads(blob)  # VULNERABLE
''',
            '''import pickle

def decode_message(payload):
    return pickle.loads(payload)  # VULNERABLE
''',
            '''import pickle

def restore_backup(content):
    return pickle.loads(content)  # VULNERABLE
''',
            '''import pickle

def import_record(raw):
    return pickle.loads(raw)  # VULNERABLE
''',
            '''import pickle

def load_job(job_data):
    return pickle.loads(job_data)  # VULNERABLE
''',
            '''import pickle

def recover_state(state):
    return pickle.loads(state)  # VULNERABLE
''',
            '''import pickle

def read_object(data):
    return pickle.loads(data)  # VULNERABLE
''',
            '''import pickle

def deserialize_payload(payload):
    return pickle.loads(payload)  # VULNERABLE
'''
        ],
        "safe": [
            '''import json

def load_data(serialized):
    return json.loads(serialized)
''',
            '''import json

def restore_session(data):
    return json.loads(data)
''',
            '''import json

def load_cache(blob):
    return json.loads(blob)
''',
            '''import json

def decode_message(payload):
    return json.loads(payload)
''',
            '''import json

def restore_backup(content):
    return json.loads(content)
''',
            '''import json

def import_record(raw):
    return json.loads(raw)
'''
        ]
    }
}


def main():
    if VULNERABLE.exists():
        shutil.rmtree(VULNERABLE)
    if SAFE.exists():
        shutil.rmtree(SAFE)

    VULNERABLE.mkdir(parents=True)
    SAFE.mkdir(parents=True)

    manifest = []

    for category, groups in CATEGORIES.items():
        if len(groups["vulnerable"]) != 10:
            raise ValueError(f"{category}: expected 10 vulnerable samples")

        for index, source in enumerate(groups["vulnerable"], start=1):
            filename = f"{category.lower()}_{index:02d}.py"
            path = VULNERABLE / filename
            path.write_text(source, encoding="utf-8")

            lines = source.splitlines()
            vulnerable_line = next(
                i for i, line in enumerate(lines, start=1)
                if "# VULNERABLE" in line
            )

            manifest.append({
                "file": f"vulnerable/{filename}",
                "label": "vulnerable",
                "category": category,
                "line": vulnerable_line
            })

        for index, source in enumerate(groups["safe"], start=1):
            filename = f"{category.lower()}_{index:02d}.py"
            path = SAFE / filename
            path.write_text(source, encoding="utf-8")

            manifest.append({
                "file": f"safe/{filename}",
                "label": "safe",
                "category": None,
                "line": None
            })

    MANIFEST.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    vulnerable_count = sum(
        item["label"] == "vulnerable" for item in manifest
    )
    safe_count = sum(item["label"] == "safe" for item in manifest)

    print(f"Dataset generated: {len(manifest)} files")
    print(f"Vulnerable: {vulnerable_count}")
    print(f"Safe: {safe_count}")
    print(f"Ground truth: {MANIFEST}")


if __name__ == "__main__":
    main()
