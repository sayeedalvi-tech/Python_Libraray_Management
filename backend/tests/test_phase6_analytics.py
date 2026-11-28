"""
Phase 6 Tests — Library Analytics Engine.

Tests:
  1. Overview & KPI metrics (/api/v1/analytics/overview)
  2. Circulation trends & monthly distributions (/api/v1/analytics/circulation-trends)
  3. Catalog analytics (/api/v1/analytics/catalog)
  4. Member demographics & borrowing penetration (/api/v1/analytics/members)
  5. Financial analytics (/api/v1/analytics/fines-payments)
  6. Data quality & source provenance audit (/api/v1/analytics/data-quality)
  7. Plotly chart JSON validation across endpoints
  8. Filtering support (date, category, source)
  9. Unauthenticated access prevention (401)
"""
import os
import sys
import pytest
from decimal import Decimal

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.models.employee import Employee
from app.services.auth_service import hash_password
from app.services import etl_service

ADMIN_PW = 'AdminAnalytics!2026'


def auth_h(token):
    return {'Authorization': f'Bearer {token}'}


@pytest.fixture(scope='module')
def analytics_seed(app):
    """Ensure dataset and test employee exist for analytics testing."""
    with app.app_context():
        from app.extensions import db
        # Import data if not already present
        etl_service.run_pipeline(
            zip_path='data/raw/merged_library.zip',
            fallback_dir='data',
            triggered_by='analytics_fixture'
        )

        admin = Employee.query.filter_by(username='analytics.admin').first()
        if not admin:
            admin = Employee(
                emp_id='E701',
                emp_name='Analytics Admin',
                position='Administrator',
                role='admin',
                branch_id='B001',
                username='analytics.admin',
                email='analytics.admin@librarynet.edu',
                password_hash=hash_password(ADMIN_PW),
                status='Active',
                must_change_password=False
            )
            db.session.add(admin)
            db.session.commit()

    return {'admin_username': 'analytics.admin'}


@pytest.fixture
def token(client, analytics_seed):
    r = client.post('/api/v1/auth/login', json={
        'username': 'analytics.admin',
        'password': ADMIN_PW
    })
    return r.get_json()['data']['access_token']


class TestAnalyticsEngine:

    def test_analytics_requires_auth(self, client):
        """All analytics endpoints require authentication."""
        endpoints = [
            '/api/v1/analytics/overview',
            '/api/v1/analytics/circulation-trends',
            '/api/v1/analytics/catalog',
            '/api/v1/analytics/members',
            '/api/v1/analytics/fines-payments',
            '/api/v1/analytics/data-quality',
        ]
        for ep in endpoints:
            r = client.get(ep)
            assert r.status_code == 401, f"{ep} unexpectedly permitted unauthenticated access"

    def test_overview_kpis(self, client, token):
        """Validate /api/v1/analytics/overview KPI metrics and source splits."""
        h = auth_h(token)
        r = client.get('/api/v1/analytics/overview', headers=h)
        assert r.status_code == 200
        data = r.get_json()['data']

        assert 'catalog' in data
        assert 'members' in data
        assert 'circulation' in data
        assert 'financials' in data
        assert 'provenance_breakdown' in data

        cat = data['catalog']
        assert cat['total_titles'] >= 500
        assert cat['total_copies'] >= 2120
        assert cat['available_copies'] <= cat['total_copies']
        assert 0.0 <= cat['utilization_rate_pct'] <= 100.0

        mem = data['members']
        assert mem['total_members'] >= 1000
        assert mem['active_members'] > 0
        assert 0.0 <= mem['active_ratio_pct'] <= 100.0

        circ = data['circulation']
        assert circ['total_loans'] >= 195
        assert circ['active_loans'] >= 0

        fin = data['financials']
        assessed = Decimal(fin['total_fines_assessed'])
        collected = Decimal(fin['total_fines_collected'])
        outstanding = Decimal(fin['outstanding_balance'])
        assert assessed >= collected
        assert outstanding == assessed - collected

        prov = data['provenance_breakdown']
        assert 'A' in prov['books']
        assert 'B' in prov['books']
        assert 'synthetic' in prov['books']

    def test_circulation_trends_and_plot(self, client, token):
        """Validate /api/v1/analytics/circulation-trends and Plotly chart JSON."""
        h = auth_h(token)
        r = client.get('/api/v1/analytics/circulation-trends', headers=h)
        assert r.status_code == 200
        data = r.get_json()['data']

        assert 'monthly_trends' in data
        assert len(data['monthly_trends']) > 0
        first_month = data['monthly_trends'][0]
        assert 'year_month' in first_month
        assert 'loan_count' in first_month

        summary = data['summary']
        assert summary['total_loans'] >= 195
        assert summary['returned_loans'] > 0
        assert summary['average_duration_days'] > 0

        # Validate Plotly JSON structure
        chart = data['chart']
        assert chart is not None
        assert 'data' in chart
        assert 'layout' in chart

    def test_circulation_trends_date_filter(self, client, token):
        """Validate date filtering on circulation trends."""
        h = auth_h(token)
        r = client.get('/api/v1/analytics/circulation-trends?start_date=2023-01-01&end_date=2023-12-31', headers=h)
        assert r.status_code == 200
        data = r.get_json()['data']
        for row in data['monthly_trends']:
            assert row['year_month'].startswith('2023')

    def test_catalog_analytics(self, client, token):
        """Validate /api/v1/analytics/catalog categories, top authors, publishers."""
        h = auth_h(token)
        r = client.get('/api/v1/analytics/catalog', headers=h)
        assert r.status_code == 200
        data = r.get_json()['data']

        assert 'categories' in data
        assert len(data['categories']) >= 24
        sample_cat = data['categories'][0]
        assert 'category_name' in sample_cat
        assert 'titles_count' in sample_cat
        assert 'total_copies' in sample_cat

        assert 'top_authors' in data
        assert len(data['top_authors']) <= 10
        assert data['top_authors'][0]['titles'] > 0

        assert 'top_publishers' in data
        assert len(data['top_publishers']) <= 10

        assert 'top_borrowed_books' in data
        assert len(data['top_borrowed_books']) <= 10

        chart = data['chart']
        assert chart is not None
        assert 'data' in chart

    def test_member_analytics(self, client, token):
        """Validate /api/v1/analytics/members status breakdown and penetration."""
        h = auth_h(token)
        r = client.get('/api/v1/analytics/members', headers=h)
        assert r.status_code == 200
        data = r.get_json()['data']

        assert data['total_members'] >= 1000
        status_bd = data['status_breakdown']
        assert 'Active' in status_bd
        assert 'Expired' in status_bd
        assert 'Suspended' in status_bd

        type_bd = data['type_breakdown']
        assert 'Standard' in type_bd or 'Student' in type_bd

        assert 0.0 <= data['borrower_penetration_pct'] <= 100.0

        chart = data['chart']
        assert chart is not None
        assert 'data' in chart

    def test_fines_payments_analytics(self, client, token):
        """Validate /api/v1/analytics/fines-payments financial collections and payment methods."""
        h = auth_h(token)
        r = client.get('/api/v1/analytics/fines-payments', headers=h)
        assert r.status_code == 200
        data = r.get_json()['data']

        assert 'total_assessed' in data
        assert 'total_collected' in data
        assert 'outstanding_balance' in data
        assert 0.0 <= data['collection_rate_pct'] <= 100.0

        assert 'payment_methods' in data
        assert len(data['payment_methods']) > 0
        methods = [m['method'] for m in data['payment_methods']]
        assert any(m in ['Cash', 'Credit Card', 'Debit Card', 'Online'] for m in methods)

        chart = data['chart']
        assert chart is not None

    def test_data_quality_analytics(self, client, token):
        """Validate /api/v1/analytics/data-quality source provenance and null audit."""
        h = auth_h(token)
        r = client.get('/api/v1/analytics/data-quality', headers=h)
        assert r.status_code == 200
        data = r.get_json()['data']

        assert 'source_provenance' in data
        prov = data['source_provenance']
        assert 'books' in prov
        assert 'members' in prov
        assert 'loans' in prov

        assert 'null_audit' in data
        nulls = data['null_audit']
        assert 'books.publication_year_nulls' in nulls
        assert 'loans.copy_id_nulls (historical)' in nulls
        assert nulls['loans.copy_id_nulls (historical)'] > 0

        assert 'quality_status' in data
        assert 'PASS' in data['quality_status']
