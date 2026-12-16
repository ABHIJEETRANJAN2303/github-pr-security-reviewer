from flask import request
from markupsafe import escape

def search_page():
    term = request.args.get("q", "")
    return "<div>" + str(escape(term)) + "</div>"
