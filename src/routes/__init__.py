"""API routes for the application."""

from flask import Blueprint
from .query_routes import query_bp
from .health_routes import health_bp

__all__ = [
    "query_bp",
    "health_bp",
]


def register_blueprints(app):
    """Register all blueprints with the Flask app.
    
    Args:
        app: The Flask application instance
    """
    app.register_blueprint(health_bp)
    app.register_blueprint(query_bp)
