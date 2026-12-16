from flask import request
from markupsafe import escape

def profile():
    bio = request.args.get("bio", "")
    return str(escape(bio))
