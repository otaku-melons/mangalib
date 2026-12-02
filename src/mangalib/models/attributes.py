from pydantic import BaseModel

class AttributeModel(BaseModel):
	"""Attribute model."""

	id: int
	name: str
	site_ids: tuple[int, ...]

class DataModel(BaseModel):
	"""Data model."""

	genres: tuple[AttributeModel, ...]
	tags: tuple[AttributeModel, ...]

class AttributesRootModel(BaseModel):
	"""Attributes root model."""

	data: DataModel
