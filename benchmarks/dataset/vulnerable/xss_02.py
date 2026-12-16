from flask import request, Response
from markupsafe import Markup

def profile():
    bio = request.args.get("bio", "")
    return Response(str(Markup(bio)))  # VULNERABLE
