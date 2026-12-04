from app import create_app
from flask import request, redirect
from hypercorn.middleware import AsyncioWSGIMiddleware
from app.shared import db

app, celery, mail = create_app()
jyaswa_app = AsyncioWSGIMiddleware(app)

@app.before_request
def redirect_non_www():
    if request.host == "jyaswa.com":
        return redirect(f"https://www.jyaswa.com{request.full_path}", code=301)