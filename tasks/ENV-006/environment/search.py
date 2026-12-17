"""Read-only full text search for the Flaskr journal."""
import json
import sqlite3
from contextlib import closing

from werkzeug.serving import run_simple
from werkzeug.wrappers import BaseRequest, BaseResponse


def search(environ, start_response):
    request = BaseRequest(environ)
    term = request.args.get("q", "").strip()
    if request.path != "/search" or not term:
        return BaseResponse("Expected /search?q=...", status=400)(environ, start_response)
    with closing(sqlite3.connect("file:/app/instance/flaskr.sqlite?mode=ro", uri=True)) as db:
        rows = db.execute(
            "SELECT id, title FROM post WHERE instr(lower(title), lower(?)) "
            "OR instr(lower(body), lower(?)) ORDER BY id", (term, term)
        ).fetchall()
    payload = [{"id": key, "title": title} for key, title in rows]
    return BaseResponse(json.dumps(payload), mimetype="application/json")(environ, start_response)


if __name__ == "__main__":
    run_simple("127.0.0.1", 5001, search)
