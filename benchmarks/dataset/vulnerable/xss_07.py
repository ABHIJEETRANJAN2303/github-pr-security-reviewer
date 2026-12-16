from flask import request
from markupsafe import Markup

def display_title():
    title = request.args.get("title", "")
    return Markup("<title>" + title + "</title>")  # VULNERABLE
