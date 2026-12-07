from sqlalchemy import Column, DateTime, Integer, String, Text, func

from app.database.database import Base


class LlmEvaluation(Base):
    __tablename__ = "llm_evaluations"

    id = Column(Integer, primary_key=True, index=True)
    evaluation_id = Column(String(64), unique=True, index=True, nullable=False)
    request_payload = Column(Text, nullable=False)
    scorecards = Column(Text, nullable=False)
    consensus = Column(Text, nullable=True)
    debate = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
