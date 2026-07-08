from flask import Blueprint

from .dashboard import dashboard_bp
from .business import business_bp
from .employees import employees_bp
from .orders import orders_bp
from .stores import stores_bp


api_v2_bp = Blueprint("api_v2", __name__, url_prefix="/api/v2")
api_v2_bp.register_blueprint(business_bp)
api_v2_bp.register_blueprint(dashboard_bp)
api_v2_bp.register_blueprint(stores_bp)
api_v2_bp.register_blueprint(employees_bp)
api_v2_bp.register_blueprint(orders_bp)
