from pathlib import Path

from pydantic import BaseModel

from ..modules.enums import ImageServerType

class AutoBuyModel(BaseModel):

	max_price: int | None = None
	filters: Path | None = None

class CustomSettingsModel(BaseModel):
	"""Custom parser settings model."""

	token: str | None = None
	images_server: ImageServerType = ImageServerType.Main
	add_free_publication_date: str = "free-publication-date"
	auto_buy: AutoBuyModel = AutoBuyModel()
