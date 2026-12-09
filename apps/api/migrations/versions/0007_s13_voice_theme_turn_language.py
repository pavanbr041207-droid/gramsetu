"""S-13: admin voice choice, theme tables, per-turn language

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('gram_panchayats', schema=None) as b:
        b.add_column(sa.Column('tts_voice', sa.String(length=40), nullable=True))
    with op.batch_alter_table('conversation_messages', schema=None) as b:
        b.add_column(sa.Column('language', sa.String(length=5), nullable=True))
    op.create_table(
        'panchayat_themes',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('panchayat_id', sa.String(length=36), nullable=False),
        sa.Column('data', sa.JSON(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('updated_by', sa.String(length=100), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['panchayat_id'], ['gram_panchayats.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_panchayat_themes_panchayat_id', 'panchayat_themes', ['panchayat_id'], unique=True)
    op.create_table(
        'panchayat_theme_history',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('panchayat_id', sa.String(length=36), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('updated_by', sa.String(length=100), nullable=True),
        sa.Column('changed_fields', sa.JSON(), nullable=False),
        sa.Column('action', sa.String(length=10), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_panchayat_theme_history_panchayat_id', 'panchayat_theme_history', ['panchayat_id'])


def downgrade() -> None:
    op.drop_table('panchayat_theme_history')
    op.drop_table('panchayat_themes')
    with op.batch_alter_table('conversation_messages', schema=None) as b:
        b.drop_column('language')
    with op.batch_alter_table('gram_panchayats', schema=None) as b:
        b.drop_column('tts_voice')
