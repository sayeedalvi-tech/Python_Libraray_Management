"""
Flask extension instances.

Instantiated here (without an app) so they can be imported anywhere
without circular imports.  Bound to the app in create_app().
"""
from sqlalchemy import MetaData
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager

# Naming convention for constraints — required so Alembic can generate
# reversible DROP CONSTRAINT statements (esp. the circular
# branches.manager_id FK created with use_alter=True).
naming_convention = {
    'ix': 'ix_%(column_0_label)s',
    'uq': 'uq_%(table_name)s_%(column_0_name)s',
    'ck': 'ck_%(table_name)s_%(constraint_name)s',
    'fk': 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
    'pk': 'pk_%(table_name)s',
}

db = SQLAlchemy(
    metadata=MetaData(naming_convention=naming_convention)
)
migrate = Migrate()
jwt = JWTManager()
