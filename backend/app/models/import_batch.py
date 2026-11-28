"""
ImportBatch model — tracks each dataset import run for reconciliation.

Provides provenance for every import operation:
  - Which files were loaded
  - How many rows were inserted / skipped / errored
  - When the import ran and who triggered it
  - Reconciliation report stored as JSON text
"""
from datetime import datetime
from app.extensions import db


class ImportBatch(db.Model):
    """Metadata for a single CSV import run."""
    __tablename__ = 'import_batches'

    batch_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    table_name = db.Column(db.String(50), nullable=False, index=True)
    source_file = db.Column(db.String(255), nullable=False)
    # Overall status
    status = db.Column(
        db.Enum('running', 'completed', 'failed', 'partial',
                name='batch_status'),
        nullable=False,
        default='running',
    )
    rows_total = db.Column(db.Integer, nullable=True)
    rows_inserted = db.Column(db.Integer, nullable=True, default=0)
    rows_skipped = db.Column(db.Integer, nullable=True, default=0)
    rows_error = db.Column(db.Integer, nullable=True, default=0)
    # JSON text field: holds reconciliation report / error details
    reconciliation_report = db.Column(db.Text, nullable=True)
    started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    finished_at = db.Column(db.DateTime, nullable=True)
    triggered_by = db.Column(db.String(50), nullable=True)   # username or 'system'

    def __repr__(self) -> str:
        return (f'<ImportBatch {self.batch_id}: {self.table_name} '
                f'[{self.status}] {self.rows_inserted} inserted>')
