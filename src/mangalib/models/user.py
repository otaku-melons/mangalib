from datetime import datetime

from pydantic import BaseModel, ConfigDict

class ContentKeysModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	quantity: int
	expires_at: datetime

class UserModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	id: int
	coin_balance: int = 0
	content_keys: tuple[ContentKeysModel, ...]

class UserRootModel(BaseModel):

	model_config = ConfigDict(frozen = True)

	data: UserModel
