"""
Phase 6: Library Analytics Routes — /api/v1/analytics/

GET    /overview              — Global library KPIs and active/historical breakdown
GET    /circulation-trends    — Monthly circulation volumes, return rates, average durations
GET    /catalog               — Distribution by category, top authors, top publishers
GET    /members               — Membership status, types, borrower penetration
GET    /fines-payments        — Fine assessments, collections, payment method distribution
GET    /data-quality          — Source provenance, null audit, import batch status
"""
from flask import Blueprint, request
from app.services import analytics_service
from app.utils.responses import success
from app.utils.decorators import any_role_required

analytics_bp = Blueprint('analytics', __name__, url_prefix='/api/v1/analytics')


@analytics_bp.route('/overview', methods=['GET'])
@any_role_required
def overview():
    """Return top-level KPIs and library overview metrics."""
    filters = request.args.to_dict(flat=True)
    data = analytics_service.get_overview(filters)
    return success(data)


@analytics_bp.route('/circulation-trends', methods=['GET'])
@any_role_required
def circulation_trends():
    """Return monthly/yearly circulation trends, return rate, and Plotly chart JSON."""
    filters = request.args.to_dict(flat=True)
    data = analytics_service.get_circulation_trends(filters)
    return success(data)


@analytics_bp.route('/catalog', methods=['GET'])
@any_role_required
def catalog():
    """Return catalog distribution by category, top authors, top publishers, and chart."""
    filters = request.args.to_dict(flat=True)
    data = analytics_service.get_catalog_analytics(filters)
    return success(data)


@analytics_bp.route('/members', methods=['GET'])
@any_role_required
def members():
    """Return member status/type distributions, borrowing activity, and chart."""
    filters = request.args.to_dict(flat=True)
    data = analytics_service.get_member_analytics(filters)
    return success(data)


@analytics_bp.route('/fines-payments', methods=['GET'])
@any_role_required
def fines_payments():
    """Return financial analysis: assessments, collections, payment methods, and chart."""
    filters = request.args.to_dict(flat=True)
    data = analytics_service.get_fines_payments_analytics(filters)
    return success(data)


@analytics_bp.route('/data-quality', methods=['GET'])
@any_role_required
def data_quality():
    """Return source provenance split, null counts audit, and import batches status."""
    data = analytics_service.get_data_quality_analytics()
    return success(data)
