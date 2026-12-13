"""Add password credentials and server-managed browser sessions."""

from alembic import op

revision = "0008_password_sessions"
down_revision = "0007_product_write_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE ims.password_credentials (
            user_id bigint PRIMARY KEY REFERENCES ims.app_users(user_id) ON DELETE RESTRICT,
            salt bytea NOT NULL CHECK (octet_length(salt) = 16),
            password_hash bytea NOT NULL CHECK (octet_length(password_hash) = 32),
            failed_attempts integer NOT NULL DEFAULT 0 CHECK (failed_attempts BETWEEN 0 AND 5),
            retry_after timestamptz
        );
        CREATE TABLE ims.app_sessions (
            session_digest bytea PRIMARY KEY CHECK (octet_length(session_digest) = 32),
            user_id bigint NOT NULL REFERENCES ims.app_users(user_id) ON DELETE RESTRICT,
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz
        );
        CREATE INDEX ix_app_sessions_user ON ims.app_sessions (user_id);

        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ims_runtime') THEN
            REVOKE SELECT ON ims.access_tokens FROM ims_runtime;
            REVOKE UPDATE (revoked_at) ON ims.access_tokens FROM ims_runtime;
            GRANT SELECT ON ims.password_credentials, ims.app_sessions TO ims_runtime;
            GRANT UPDATE (failed_attempts, retry_after) ON ims.password_credentials TO ims_runtime;
            GRANT INSERT ON ims.app_sessions TO ims_runtime;
            GRANT UPDATE (revoked_at) ON ims.app_sessions TO ims_runtime;
          END IF;
        END $$;
    """)


def downgrade() -> None:
    raise RuntimeError("Preserve credentials and sessions; restore a reviewed backup")
