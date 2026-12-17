"""initial schema (baseline: analyses, feedback, incidents)

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-16 21:56:28.505584

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "storedanalysis",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pr_number", sa.Integer(), nullable=False),
        sa.Column("service", sa.String(), nullable=False),
        sa.Column("memory_used", sa.Boolean(), nullable=False),
        sa.Column("risk_score", sa.Integer(), nullable=False),
        sa.Column("risk_level", sa.String(), nullable=False),
        sa.Column("report_json", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("storedanalysis", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_storedanalysis_memory_used"), ["memory_used"], unique=False)
        batch_op.create_index(batch_op.f("ix_storedanalysis_pr_number"), ["pr_number"], unique=False)
        batch_op.create_index(batch_op.f("ix_storedanalysis_service"), ["service"], unique=False)

    op.create_table(
        "storedfeedback",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("analysis_id", sa.Integer(), nullable=False),
        sa.Column("pr_number", sa.Integer(), nullable=False),
        sa.Column("service", sa.String(), nullable=False),
        sa.Column("warning_id", sa.String(), nullable=False),
        sa.Column("warning_title", sa.String(), nullable=False),
        sa.Column("config_keys_json", sa.String(), nullable=False),
        sa.Column("verdict", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("reviewer", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("storedfeedback", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_storedfeedback_analysis_id"), ["analysis_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_storedfeedback_pr_number"), ["pr_number"], unique=False)
        batch_op.create_index(batch_op.f("ix_storedfeedback_service"), ["service"], unique=False)

    op.create_table(
        "storedincident",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("incident_id", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("severity", sa.String(), nullable=False),
        sa.Column("service", sa.String(), nullable=False),
        sa.Column("started_at", sa.String(), nullable=False),
        sa.Column("duration_min", sa.Integer(), nullable=False),
        sa.Column("customer_impact", sa.String(), nullable=False),
        sa.Column("root_cause_commit_sha", sa.String(), nullable=False),
        sa.Column("root_cause_summary", sa.String(), nullable=False),
        sa.Column("config_keys_json", sa.String(), nullable=False),
        sa.Column("resolution", sa.String(), nullable=False),
        sa.Column("resolved_by", sa.String(), nullable=False),
        sa.Column("error_logs_json", sa.String(), nullable=False),
        sa.Column("tags_json", sa.String(), nullable=False),
        sa.Column("postmortem_md", sa.String(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("storedincident", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_storedincident_incident_id"), ["incident_id"], unique=True)
        batch_op.create_index(batch_op.f("ix_storedincident_service"), ["service"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("storedincident", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_storedincident_service"))
        batch_op.drop_index(batch_op.f("ix_storedincident_incident_id"))
    op.drop_table("storedincident")
    with op.batch_alter_table("storedfeedback", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_storedfeedback_service"))
        batch_op.drop_index(batch_op.f("ix_storedfeedback_pr_number"))
        batch_op.drop_index(batch_op.f("ix_storedfeedback_analysis_id"))
    op.drop_table("storedfeedback")
    with op.batch_alter_table("storedanalysis", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_storedanalysis_service"))
        batch_op.drop_index(batch_op.f("ix_storedanalysis_pr_number"))
        batch_op.drop_index(batch_op.f("ix_storedanalysis_memory_used"))
    op.drop_table("storedanalysis")
