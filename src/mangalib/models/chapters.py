from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

class RestrictedViewModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	is_open: bool
	expired_at: datetime
	price: int | None
	can_open_with_content_key: bool | None = None

class TeamModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	id: int
	name: str

class BranchModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	id: int
	branch_id: int | None
	teams: tuple[TeamModel, ...]
	moderation: Any = None
	restricted_view: RestrictedViewModel | None = None

class ChapterModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	id: int
	index: int
	volume: int | float
	number: int | float
	name: str | None
	branches: tuple[BranchModel, ...]

class ChaptersRootModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	data: tuple[ChapterModel, ...]
