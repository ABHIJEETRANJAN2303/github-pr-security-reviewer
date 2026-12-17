
import sqlite3
import subprocess
from flask import Flask, request

app = Flask(__name__)

# VULNERABILITY 1: Hardcoded credentials
DATABASE_PASSWORD = "admin123"
API_KEY = "sk_test_1234567890abcdef"

def get_user(user_id):
    connection = sqlite3.connect("users.db")
    cursor = connection.cursor()

    # VULNERABILITY 2: SQL Injection
    query = f"SELECT * FROM users WHERE id = '{user_id}'"
    cursor.execute(query)

    return cursor.fetchall()


@app.route("/search")
def search():
    username = request.args.get("username")

    # VULNERABILITY 3: Command Injection
    result = subprocess.check_output(
        f"echo Searching for {username}",
        shell=True
    )

    return result.decode()


@app.route("/calculate")
def calculate():
    expression = request.args.get("expression")

    # VULNERABILITY 4: Arbitrary Code Execution
    result = eval(expression)

    return str(result)


@app.route("/run")
def run_command():
    command = request.args.get("command")

    # VULNERABILITY 5: Command Injection
    subprocess.run(command, shell=True)

    return "Command executed"


if __name__ == "__main__":
    app.run(debug=True)
