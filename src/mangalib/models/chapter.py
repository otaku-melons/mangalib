from pydantic import BaseModel, ConfigDict

from .chapters import RestrictedViewModel

class ModerationModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	id: int
	label: str

class PageModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	id: int
	image: str
	height: int
	width: int
	url: str

class ChapterContentModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	id: int
	manga_id: int
	moderated: ModerationModel
	restricted_view: RestrictedViewModel | None = None
	pages: tuple[PageModel, ...] | None = None

class ChapterRootModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	data: ChapterContentModel
