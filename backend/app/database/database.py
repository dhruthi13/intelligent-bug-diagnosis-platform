from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./bug_database.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def create_database() -> None:
    from app.models.bug import BugReport  # noqa: F401
    from app.models.evaluation import LlmEvaluation  # noqa: F401
    from app.models.user import AuthSession, PasswordResetToken, User  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Add Milestone 2-4 and Auth columns safely to existing SQLite databases.
    with engine.begin() as connection:
        existing_bug_cols = {
            row[1]
            for row in connection.exec_driver_sql("PRAGMA table_info(bug_reports)").fetchall()
        }
        bug_migrations = {
            "triage_analysis": "ALTER TABLE bug_reports ADD COLUMN triage_analysis TEXT",
            "log_analysis": "ALTER TABLE bug_reports ADD COLUMN log_analysis TEXT",
            "root_cause_analysis": "ALTER TABLE bug_reports ADD COLUMN root_cause_analysis TEXT",
            "duplicate_detection": "ALTER TABLE bug_reports ADD COLUMN duplicate_detection TEXT",
            "remediation": "ALTER TABLE bug_reports ADD COLUMN remediation TEXT",
            "agent_failures": "ALTER TABLE bug_reports ADD COLUMN agent_failures TEXT",
            "resolution_status": "ALTER TABLE bug_reports ADD COLUMN resolution_status VARCHAR(30) DEFAULT 'unresolved'",
            "confirmed_resolution": "ALTER TABLE bug_reports ADD COLUMN confirmed_resolution TEXT",
            "confirmed_fix_details": "ALTER TABLE bug_reports ADD COLUMN confirmed_fix_details TEXT",
            "confirmed_root_cause": "ALTER TABLE bug_reports ADD COLUMN confirmed_root_cause TEXT",
            "kb_approved": "ALTER TABLE bug_reports ADD COLUMN kb_approved INTEGER DEFAULT 0",
            "kb_indexed": "ALTER TABLE bug_reports ADD COLUMN kb_indexed INTEGER DEFAULT 0",
            "kb_indexing_error": "ALTER TABLE bug_reports ADD COLUMN kb_indexing_error TEXT",
            "resolved_at": "ALTER TABLE bug_reports ADD COLUMN resolved_at DATETIME",
            "kb_approved_at": "ALTER TABLE bug_reports ADD COLUMN kb_approved_at DATETIME",
            "analysis_status": "ALTER TABLE bug_reports ADD COLUMN analysis_status VARCHAR(30) DEFAULT 'pending'",
            "owner_id": "ALTER TABLE bug_reports ADD COLUMN owner_id INTEGER",
            "expected_behavior": "ALTER TABLE bug_reports ADD COLUMN expected_behavior TEXT",
            "actual_behavior": "ALTER TABLE bug_reports ADD COLUMN actual_behavior TEXT",
            "steps_to_reproduce": "ALTER TABLE bug_reports ADD COLUMN steps_to_reproduce TEXT",
            "environment": "ALTER TABLE bug_reports ADD COLUMN environment VARCHAR(255)",
            "source_code": "ALTER TABLE bug_reports ADD COLUMN source_code TEXT",
        }
        for column_name, statement in bug_migrations.items():
            if column_name not in existing_bug_cols:
                connection.exec_driver_sql(statement)

        existing_user_cols = {
            row[1]
            for row in connection.exec_driver_sql("PRAGMA table_info(users)").fetchall()
        }
        user_migrations = {
            "full_name": "ALTER TABLE users ADD COLUMN full_name VARCHAR(120)",
            "preferences": "ALTER TABLE users ADD COLUMN preferences TEXT",
        }
        for column_name, statement in user_migrations.items():
            if column_name not in existing_user_cols:
                connection.exec_driver_sql(statement)
