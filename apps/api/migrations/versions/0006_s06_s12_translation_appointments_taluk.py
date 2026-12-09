"""S-06..S-12: complaint translations, appointments, taluk officers, citizen photo retention

Revision ID: 0006
Revises: 0005
"""
from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # S-11: a TALUK_OFFICER user is tied to one taluk
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('taluk', sa.String(length=100), nullable=True))
        batch_op.create_index('ix_users_taluk', ['taluk'], unique=False)

    # S-08: optional citizen photos are deleted after a retention date
    with op.batch_alter_table('attachments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('retention_until', sa.DateTime(), nullable=True))

    # S-06: cached officer translations (the original text stays untouched)
    op.create_table(
        'complaint_translations',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('complaint_id', sa.String(length=36), nullable=False),
        sa.Column('target_language', sa.String(length=5), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('transcript', sa.Text(), nullable=True),
        sa.Column('provider', sa.String(length=40), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['complaint_id'], ['complaints.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('complaint_id', 'target_language', name='uq_translation_complaint_lang'),
    )
    op.create_index('ix_complaint_translations_complaint_id', 'complaint_translations', ['complaint_id'])

    # S-10: appointments with a serial number that is unique within each day
    op.create_table(
        'appointments',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('appointment_date', sa.Date(), nullable=False),
        sa.Column('serial_number', sa.Integer(), nullable=False),
        sa.Column('citizen_name', sa.String(length=100), nullable=False),
        sa.Column('citizen_phone', sa.String(length=20), nullable=False),
        sa.Column('complaint_id', sa.String(length=36), nullable=True),
        sa.Column('employee_id', sa.String(length=36), nullable=True),
        sa.Column('purpose', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('forwarded_reason', sa.String(length=500), nullable=True),
        sa.Column('forwarded_by_id', sa.String(length=36), nullable=True),
        sa.Column('forwarded_at', sa.DateTime(), nullable=True),
        sa.Column('admin_note', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['complaint_id'], ['complaints.id']),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('appointment_date', 'serial_number', name='uq_appointment_day_serial'),
    )
    op.create_index('ix_appointments_appointment_date', 'appointments', ['appointment_date'])
    op.create_index('ix_appointments_citizen_phone', 'appointments', ['citizen_phone'])
    op.create_index('ix_appointments_complaint_id', 'appointments', ['complaint_id'])
    op.create_index('ix_appointments_employee_id', 'appointments', ['employee_id'])
    op.create_index('ix_appointments_status', 'appointments', ['status'])


def downgrade() -> None:
    op.drop_table('appointments')
    op.drop_table('complaint_translations')
    with op.batch_alter_table('attachments', schema=None) as batch_op:
        batch_op.drop_column('retention_until')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_index('ix_users_taluk')
        batch_op.drop_column('taluk')
