from flask import request
from markupsafe import Markup

def greeting():
    username = request.cookies.get("user", "")
    return Markup("<h2>Welcome " + username + "</h2>")  # VULNERABLE
