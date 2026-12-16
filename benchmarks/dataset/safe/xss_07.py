from flask import request
from markupsafe import escape

def display_title():
    title = request.args.get("title", "")
    return "<title>" + str(escape(title)) + "</title>"
