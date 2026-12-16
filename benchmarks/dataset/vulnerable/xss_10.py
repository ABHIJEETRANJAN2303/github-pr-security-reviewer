from flask import request
from markupsafe import Markup

def show_result():
    result = request.args.get("result", "")
    return Markup("<section>" + result + "</section>")  # VULNERABLE
