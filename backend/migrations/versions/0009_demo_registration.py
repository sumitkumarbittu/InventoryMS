"""Offer optional viewer-only registration for isolated demo installations."""

from alembic import op

revision = "0009_demo_registration"
down_revision = "0008_password_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION ims.register_demo_viewer(p_subject text, p_salt bytea, p_hash bytea)
        RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
        DECLARE new_user_id bigint;
        BEGIN
          IF p_subject !~ '^[A-Za-z0-9][A-Za-z0-9_.@+-]{0,119}$' THEN
            RETURN false;
          END IF;
          PERFORM pg_advisory_xact_lock(81241467);
          IF (SELECT count(*) FROM ims.app_users WHERE role = 'reader') >= 50 THEN
            RETURN false;
          END IF;
          INSERT INTO ims.app_users(subject, role) VALUES (p_subject, 'reader')
          ON CONFLICT (subject) DO NOTHING RETURNING user_id INTO new_user_id;
          IF new_user_id IS NULL THEN
            RETURN false;
          END IF;
          INSERT INTO ims.password_credentials(user_id, salt, password_hash)
          VALUES (new_user_id, p_salt, p_hash);
          RETURN true;
        END;
        $$;
        REVOKE ALL ON FUNCTION ims.register_demo_viewer(text, bytea, bytea) FROM PUBLIC;
    """)


def downgrade() -> None:
    op.execute("DROP FUNCTION ims.register_demo_viewer(text, bytea, bytea)")
