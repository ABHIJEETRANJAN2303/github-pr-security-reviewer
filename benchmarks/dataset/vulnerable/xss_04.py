from flask import request
from markupsafe import Markup

def search_page():
    term = request.args.get("q", "")
    return Markup("<div>" + term + "</div>")  # VULNERABLE
