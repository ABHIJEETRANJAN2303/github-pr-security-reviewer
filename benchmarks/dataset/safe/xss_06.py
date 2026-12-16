from flask import request
from markupsafe import escape

def message():
    content = request.form.get("message", "")
    return str(escape(content))
