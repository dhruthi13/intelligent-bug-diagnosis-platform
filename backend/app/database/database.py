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

    Base.metadata.create_all(bind=engine)

    # Add Milestone 2 columns to SQLite databases created in Milestone 1.
    with engine.begin() as connection:
        existing = {
            row[1]
            for row in connection.exec_driver_sql("PRAGMA table_info(bug_reports)").fetchall()
        }
        migrations = {
            "triage_analysis": "ALTER TABLE bug_reports ADD COLUMN triage_analysis TEXT",
            "log_analysis": "ALTER TABLE bug_reports ADD COLUMN log_analysis TEXT",
            "root_cause_analysis": "ALTER TABLE bug_reports ADD COLUMN root_cause_analysis TEXT",
            "duplicate_detection": "ALTER TABLE bug_reports ADD COLUMN duplicate_detection TEXT",
            "remediation": "ALTER TABLE bug_reports ADD COLUMN remediation TEXT",
            "agent_failures": "ALTER TABLE bug_reports ADD COLUMN agent_failures TEXT",
            "analysis_status": "ALTER TABLE bug_reports ADD COLUMN analysis_status VARCHAR(30) DEFAULT 'pending'",
        }
        for column_name, statement in migrations.items():
            if column_name not in existing:
                connection.exec_driver_sql(statement)
