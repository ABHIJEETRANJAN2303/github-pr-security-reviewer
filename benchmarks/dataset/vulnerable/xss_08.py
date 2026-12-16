from flask import request
from markupsafe import Markup

def status():
    status_text = request.args.get("status", "")
    return Markup("<span>" + status_text + "</span>")  # VULNERABLE
