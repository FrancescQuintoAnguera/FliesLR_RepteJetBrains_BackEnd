from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import ScoreTransaction


class ScoreRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def get_user_history(self, user_id: str) -> list[ScoreTransaction]:
        statement = (
            select(ScoreTransaction)
            .where(ScoreTransaction.user_id == user_id)
            .order_by(ScoreTransaction.created_at.desc(), ScoreTransaction.id)
        )
        return list(self.database.scalars(statement))
