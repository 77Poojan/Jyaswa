from __future__ import annotations

import re

from flask import Blueprint, Flask, Response, current_app, jsonify

swagger_routes = Blueprint("swagger", __name__)

PATH_PARAMETER_PATTERN = re.compile(r"<(?:[^:<>]+:)?([^<>]+)>")
HTTP_METHODS = ("get", "post", "put", "patch", "delete")


def _openapi_path(path: str) -> str:
    return PATH_PARAMETER_PATTERN.sub(r"{\1}", path)


def _path_parameters(path: str) -> list[dict]:
    parameters = []
    for name in PATH_PARAMETER_PATTERN.findall(path):
        parameters.append(
            {
                "name": name,
                "in": "path",
                "required": True,
                "schema": {"type": "string"},
            }
        )
    return parameters


def _tag_for_path(path: str) -> str:
    segments = [segment for segment in path.strip("/").split("/") if segment]
    if not segments:
        return "General"
    if segments[0] in {"swagger", "static"}:
        return "Documentation"
    return segments[0].replace("-", " ").title()


def _operation_id(endpoint: str, method: str) -> str:
    operation_name = endpoint.replace(".", "_")
    return f"{method}_{operation_name}"


def _summary_and_description(view) -> tuple[str, str]:
    docstring = (view.__doc__ or "").strip()
    if not docstring:
        return view.__name__.replace("_", " ").title(), ""

    lines = [line.strip() for line in docstring.splitlines()]
    summary = lines[0]
    description = "\n".join(lines[1:]).strip()
    return summary, description


def _request_body(method: str) -> dict | None:
    if method not in {"post", "put", "patch"}:
        return None
    return {
        "required": False,
        "content": {
            "application/json": {
                "schema": {"type": "object", "additionalProperties": True}
            }
        },
    }


def build_openapi_spec(app: Flask) -> dict:
    paths: dict[str, dict] = {}

    for rule in sorted(app.url_map.iter_rules(), key=lambda item: item.rule):
        if rule.endpoint == "static" or rule.rule.startswith("/swagger"):
            continue

        openapi_path = _openapi_path(rule.rule)
        operations = paths.setdefault(openapi_path, {})
        view = app.view_functions.get(rule.endpoint)
        summary, description = (
            _summary_and_description(view)
            if view
            else (
                rule.endpoint,
                "",
            )
        )

        for method in HTTP_METHODS:
            if method.upper() not in rule.methods:
                continue

            operation: dict = {
                "tags": [_tag_for_path(rule.rule)],
                "summary": summary,
                "operationId": _operation_id(rule.endpoint, method),
                "parameters": _path_parameters(rule.rule),
                "responses": {
                    "200": {"description": "Successful response"},
                    "400": {"description": "Invalid request"},
                    "401": {"description": "Authentication required"},
                    "404": {"description": "Resource not found"},
                    "500": {"description": "Internal server error"},
                },
            }
            if description:
                operation["description"] = description

            request_body = _request_body(method)
            if request_body:
                operation["requestBody"] = request_body

            operations[method] = operation

    return {
        "openapi": "3.0.3",
        "info": {
            "title": app.config.get("APP_NAME", "Jyaswa API"),
            "version": app.config.get("APP_VERSION", "1.0.0"),
            "description": "API documentation for Jyaswa.",
        },
        "servers": [{"url": "/", "description": "Current server"}],
        "tags": [
            {"name": name}
            for name in sorted(
                {
                    operation["tags"][0]
                    for path in paths.values()
                    for operation in path.values()
                }
            )
        ],
        "paths": paths,
        "components": {
            "securitySchemes": {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                }
            }
        },
    }


@swagger_routes.get("/swagger.json")
def swagger_spec():
    return jsonify(build_openapi_spec(current_app))


@swagger_routes.get("/swagger")
@swagger_routes.get("/swagger/")
def swagger_ui():
    html = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Jyaswa API Documentation</title>
    <link
      rel="stylesheet"
      href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css"
    />
  </head>
  <body>
    <div id="swagger-ui"></div>
    <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
    <script>
      window.ui = SwaggerUIBundle({
        url: "/swagger.json",
        dom_id: "#swagger-ui",
        deepLinking: true,
        displayRequestDuration: true,
        filter: true,
        persistAuthorization: true
      });
    </script>
  </body>
</html>"""
    return Response(html, mimetype="text/html")


def register_swagger(app: Flask) -> None:
    app.register_blueprint(swagger_routes)
