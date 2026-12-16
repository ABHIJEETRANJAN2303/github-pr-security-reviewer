from flask import request
from markupsafe import escape

def comment():
    text = request.form.get("comment", "")
    return "<p>" + str(escape(text)) + "</p>"
