from flask import request
from markupsafe import Markup

def render_notice():
    notice = request.form.get("notice", "")
    return Markup("<div>" + notice + "</div>")  # VULNERABLE
