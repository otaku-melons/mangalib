from datetime import UTC, datetime

from sqlmodel import Field, SQLModel

class Receipt(SQLModel, table = True):

	__tablename__: str = "receipts"

	user_id: int
	title_id: int
	chapter_id: int = Field(primary_key = True, unique = True)
	price: int
	date: datetime = Field(default_factory = lambda: datetime.now(UTC))
