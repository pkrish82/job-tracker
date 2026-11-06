"""application full text search

Hand-written: Alembic cannot autogenerate functions or triggers.

applications.search_vector combines the role title and company name (weight A) with the
company notes and timeline summaries (weight C). A generated column cannot read other
tables, so triggers on applications, companies and events keep it current.

Revision ID: 4d7a5a070b8b
Revises: cb4134feaf1d

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "4d7a5a070b8b"
down_revision: str | Sequence[str] | None = "cb4134feaf1d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("applications", sa.Column("search_vector", postgresql.TSVECTOR(), nullable=True))

    op.execute(
        """
        CREATE FUNCTION application_search_vector(
            p_application_id uuid, p_role_title text, p_company_id uuid
        ) RETURNS tsvector LANGUAGE sql STABLE AS $$
            SELECT setweight(to_tsvector('english', p_role_title), 'A')
                || setweight(to_tsvector('english', coalesce(
                       (SELECT name FROM companies WHERE id = p_company_id), '')), 'A')
                || setweight(to_tsvector('english', coalesce(
                       (SELECT notes FROM companies WHERE id = p_company_id), '')), 'C')
                || setweight(to_tsvector('english', coalesce(
                       (SELECT string_agg(summary, ' ') FROM events
                        WHERE application_id = p_application_id), '')), 'C')
        $$
        """
    )

    op.execute(
        """
        CREATE FUNCTION applications_set_search_vector() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            NEW.search_vector := application_search_vector(
                NEW.id, NEW.role_title, NEW.company_id
            );
            RETURN NEW;
        END
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_applications_search_vector
        BEFORE INSERT OR UPDATE OF role_title, company_id ON applications
        FOR EACH ROW EXECUTE FUNCTION applications_set_search_vector()
        """
    )

    op.execute(
        """
        CREATE FUNCTION companies_refresh_search_vectors() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE applications
            SET search_vector = application_search_vector(id, role_title, company_id)
            WHERE company_id = NEW.id;
            RETURN NULL;
        END
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_companies_search_vector
        AFTER UPDATE OF name, notes ON companies
        FOR EACH ROW EXECUTE FUNCTION companies_refresh_search_vectors()
        """
    )

    op.execute(
        """
        CREATE FUNCTION events_refresh_search_vector() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE
            target uuid;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                target := OLD.application_id;
            ELSE
                target := NEW.application_id;
            END IF;
            UPDATE applications
            SET search_vector = application_search_vector(id, role_title, company_id)
            WHERE id = target;
            RETURN NULL;
        END
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_events_search_vector
        AFTER INSERT OR DELETE OR UPDATE OF summary ON events
        FOR EACH ROW EXECUTE FUNCTION events_refresh_search_vector()
        """
    )

    # Backfill existing rows, then require a value from here on.
    op.execute(
        "UPDATE applications "
        "SET search_vector = application_search_vector(id, role_title, company_id)"
    )
    op.alter_column("applications", "search_vector", nullable=False)
    op.create_index(
        "ix_applications_search_vector",
        "applications",
        ["search_vector"],
        unique=False,
        postgresql_using="gin",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_applications_search_vector", table_name="applications", postgresql_using="gin"
    )
    op.execute("DROP TRIGGER trg_events_search_vector ON events")
    op.execute("DROP FUNCTION events_refresh_search_vector()")
    op.execute("DROP TRIGGER trg_companies_search_vector ON companies")
    op.execute("DROP FUNCTION companies_refresh_search_vectors()")
    op.execute("DROP TRIGGER trg_applications_search_vector ON applications")
    op.execute("DROP FUNCTION applications_set_search_vector()")
    op.execute("DROP FUNCTION application_search_vector(uuid, text, uuid)")
    op.drop_column("applications", "search_vector")
