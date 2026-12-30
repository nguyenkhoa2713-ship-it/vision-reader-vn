"""video va duyet ban sua

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = depends_on = None

PENDING = sa.text("review_status = 'pending'")


def upgrade() -> None:
    op.add_column("results", sa.Column("time_seconds", sa.Double(), nullable=True))
    op.add_column("corrections", sa.Column("reviewer_id", sa.Integer(), nullable=True))
    op.add_column("corrections", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key("fk_corrections_reviewer", "corrections", "users",
                          ["reviewer_id"], ["id"], ondelete="SET NULL")
    # bản cũ cho phép nhiều bản chờ duyệt: giữ bản mới nhất, không xóa dữ liệu
    op.execute("""UPDATE corrections SET review_status = 'rejected'
        WHERE review_status = 'pending' AND id NOT IN (
            SELECT max(id) FROM corrections WHERE review_status = 'pending' GROUP BY result_id)""")
    op.create_index("uq_corrections_pending", "corrections", ["result_id"],
                    unique=True, postgresql_where=PENDING)


def downgrade() -> None:
    op.drop_index("uq_corrections_pending", table_name="corrections")
    op.drop_constraint("fk_corrections_reviewer", "corrections", type_="foreignkey")
    op.drop_column("corrections", "reviewed_at")
    op.drop_column("corrections", "reviewer_id")
    op.drop_column("results", "time_seconds")
