from flask import request
from markupsafe import escape

def greeting():
    username = request.cookies.get("user", "")
    return "<h2>Welcome " + str(escape(username)) + "</h2>"
