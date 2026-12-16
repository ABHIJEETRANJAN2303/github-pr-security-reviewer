from flask import request
from markupsafe import Markup

def comment():
    text = request.form.get("comment", "")
    return Markup("<p>" + text + "</p>")  # VULNERABLE
