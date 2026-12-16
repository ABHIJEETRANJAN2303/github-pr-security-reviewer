from flask import request
from markupsafe import escape

def hello():
    name = request.args.get("name", "")
    return "<h1>" + str(escape(name)) + "</h1>"
