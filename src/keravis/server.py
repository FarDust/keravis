from io import BytesIO
from pathlib import Path

import numpy as np
from flask import (
    Flask,
    Response,
    json,
    make_response,
    render_template,
    request,
    send_from_directory,
)

from keravis.process_arrays import array_to_image

WEB = Path(__file__).parent / "web"


def create_app(settings):
    root = settings.root.resolve()
    app = Flask(
        __name__, template_folder=WEB / "templates", static_folder=WEB / "static"
    )

    def send_json(directory, name):
        with open(directory / name) as file:
            return Response(json.dumps(json.load(file)))

    @app.after_request
    def add_header(r):
        """Tell browsers and proxies to check for a new version on every visit."""
        r.headers["Pragma"] = "no-cache"
        r.headers["Expires"] = "0"
        r.headers["Cache-Control"] = "public, max-age=0"
        return r

    @app.route("/")
    def hello():
        return render_template("index.html")

    @app.route("/assets/<path:path>")
    def send_assets(path):
        return send_from_directory(WEB / "assets", path)

    @app.route("/logs/<path:path>")
    def send_logs(path):
        return send_from_directory(root / "logs", path)

    @app.route("/img/<path:path>")
    def send_img(path):
        return send_from_directory(WEB / "img", path)

    @app.route("/image", methods=["POST"])
    def image():
        output = BytesIO()
        matrix = request.get_json()
        matrix = np.array(matrix).reshape(len(matrix[0]), -1)
        array_to_image(matrix, output)
        response = make_response(output.getvalue())
        response.headers.set("Content-Type", "image/png")
        response.headers.set(
            "Content-Disposition", "attachment", filename="tooltip.png"
        )
        return response

    @app.route("/network/<json_file>", methods=["GET"])
    def network(json_file):
        return send_json(root / "logs" / "history", json_file)

    @app.route("/game_data/<json_file>", methods=["GET"])
    def game_data(json_file):
        return send_json(root / "game_data", json_file)

    @app.route("/data/<json_file>", methods=["GET"])
    def data(json_file):
        return send_json(root, json_file)

    return app
