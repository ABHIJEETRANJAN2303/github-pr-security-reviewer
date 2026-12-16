from flask import request
from markupsafe import Markup

def message():
    content = request.form.get("message", "")
    return Markup(content)  # VULNERABLE
