from flask import Flask, jsonify, send_from_directory

from api_v2.imports import import_bp
from api_v2 import api_v2_bp


def create_app():
    app = Flask(__name__, static_folder=".", static_url_path="")
    app.register_blueprint(api_v2_bp)
    app.register_blueprint(import_bp)

    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        return response

    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "api": "v2"})

    @app.route("/favicon.ico")
    def favicon():
        return "", 204

    @app.route("/")
    def index():
        return send_from_directory(".", "index.html")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
