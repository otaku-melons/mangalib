import base64
from typing import TYPE_CHECKING, Any

import orjson
from sqlmate import SQLMate, create_engine

from dublib.functions.filesystem import text

from ...models.chapter import ChapterContentModel
from ...models.user import UserRootModel
from .models import Receipt

if TYPE_CHECKING:
	from pathlib import Path

	from dublib.web_requestor import WebRequestor

	from melon.core.system_objects.printer import Printer
	from melon.sdk.fetcher import Fetcher

	from ... import SourceOperator

class Buyer:
	"""Chapters buyer."""

	def __init__(self, source_operator: "SourceOperator"):
		"""
		Chapters buyer.

		Args:
			source_operator (SourceOperator): Source operator.
		"""

		self.__source_operator: SourceOperator = source_operator

		self.__sqlmate: SQLMate = SQLMate(create_engine(f"sqlite:///{self.source_operator.temp_directory}/purchasing.db", echo = False))
		self.__filters: tuple[int, ...] | None = self.__load_filters()
		self.__user_id: int | None = None
		self.__coins: int = 0
		self.__keys: int = 0

		self.__is_finances_updated: bool = False

		self.__sqlmate.initialize_database(Receipt.metadata)

	def buy_chapter(self, chapter: ChapterContentModel) -> bool:
		"""
		Buy chapter. If content keys allowed and available, there are will be used.

		Args:
			chapter (ChapterContentModel): Chapter content model.

		Returns:
			bool: `True` if operation successful.
		"""

		if not chapter.restricted_view:
			return False

		if self.__filters is not None and chapter.manga_id not in self.__filters:
			return False

		if not self.__is_finances_updated:
			self.update_finances()
			self.__is_finances_updated = True

		is_successful: bool = False
		price: int = 0

		if chapter.restricted_view.can_open_with_content_key and self.__keys:
			price = 0
			is_successful = self.__unlock_chapter_with_key(chapter.id)

		elif chapter.restricted_view.price:
			price: int = chapter.restricted_view.price
			max_price: int | None = self.source_operator.settings.custom.auto_buy.max_price

			if max_price and price > max_price:
				self.source_operator.portals.printer.emit(f"Chapter {chapter.id} is too expensive ({price} coins).", origin = "buyer")
				return False

			if self.__coins < price:
				self.source_operator.portals.printer.warning("There aren’t enough coins to buy chapter.", origin = "buyer")
				return False

			is_successful = self.__buy_chapter(chapter.id, chapter.restricted_view.price)

		if is_successful:
			self.__create_receipt(chapter.manga_id, chapter.id, price)

		return is_successful

	def update_finances(self) -> None:
		"""Update user finances if token available."""

		if not self.source_operator.settings.custom.token:
			return

		response = self.fetcher.get(
			url = f"https://{self.source_operator.api_domain}/api/auth/me",
			model = UserRootModel,
			error_message = "Unable request account finances.",
		)

		self.__user_id = response.data.id
		self.__coins = response.data.coin_balance
		self.__keys = sum(item.quantity for item in response.data.content_keys)
		self.printer.emit(f"Account balance: {self.__coins} coins, {self.__keys} keys.", origin = "buyer")

	@property
	def fetcher(self) -> "Fetcher":
		"""REST fetcher."""

		return self.__source_operator.fetcher

	@property
	def printer(self) -> "Printer":
		"""Output manager."""

		return self.__source_operator.portals.printer

	@property
	def requestor(self) -> "WebRequestor":
		"""Source operator."""

		return self.__source_operator.requestor

	@property
	def source_operator(self) -> "SourceOperator":
		"""Source operator."""

		return self.__source_operator

	def __buy_chapter(self, chapter_id: int, price: int) -> bool:
		"""
		Buy chapter.

		Args:
			chapter_id (int): Chapter ID.
			price (int): Chapter price in coins do update finances.

		Returns:
			bool: `True` if operation successful.
		"""

		response = self.requestor.post(f"https://{self.source_operator.api_domain}/api/payment/chapter/{chapter_id}/open")

		if response.status_code == 400:
			self.update_finances()
			return False

		if not response.ok or not response.json:
			self.source_operator.portals.request_error(response, "Unable buy chapter.")

		self.__coins -= price
		self.source_operator.portals.printer.emit(f"Chapter {chapter_id} bought for {price} coins.", origin = "buyer")

		return True

	def __create_receipt(self, title_id: int, chapter_id: int, price: int) -> None:
		"""
		Create receipt.

		Args:
			title_id (int): Title ID.
			chapter_id (int): Chapter ID.
			price (int): Price. `0` if content key used.
		"""

		if self.__user_id is None:
			self.__user_id = self.__get_user_id_from_token()

		receipt = Receipt(
			user_id = self.__user_id,
			title_id = title_id,
			chapter_id = chapter_id,
			price = price,
		)

		with self.__sqlmate.session_maker() as session:
			session.add(receipt)
			session.commit()

	def __get_user_id_from_token(self) -> int:
		"""
		Get user ID from token.

		Returns:
			int: User ID.
		"""

		authorization_headers: dict[str, Any] = self.requestor.config.headers.authorization.headers
		token: str | None = authorization_headers.get("authorization")

		if not token:
			self.source_operator.portals.authorization_required("Unable get user ID without token.")

		payload_b64: str = token.split(".")[1]
		payload_b64 += "=" * (-len(payload_b64) % 4)
		decoded_bytes: bytes = base64.urlsafe_b64decode(payload_b64)
		payload: dict[str, Any] = orjson.loads(decoded_bytes)

		user_id: str | None = payload.get("sub")

		if not user_id:
			self.source_operator.portals.authorization_required("Unable to parse user ID from token.")

		return int(user_id)

	def __load_filters(self) -> tuple[int, ...] | None:
		"""
		Load filters for buyer.

		Returns:
			tuple[int, ...] | None: Books ID in which buys allowed or `None` if all allowed.
		"""

		if not self.source_operator.settings.custom.auto_buy.filters:
			return

		filters_file: Path = self.source_operator.parser_operator.configs_directory / self.source_operator.settings.custom.auto_buy.filters
		values: tuple[str, ...] = tuple(text.read(filters_file, split = True, strip_level = 2))
		books_id: tuple[int, ...] = tuple(int(item) for item in values)

		if books_id:
			self.source_operator.portals.printer.debug(f"Filters for chapters auto byer loaded: {len(books_id)}.", origin = "buyer")

		return books_id

	def __unlock_chapter_with_key(self, chapter_id: int) -> bool:
		"""
		Unlock chapter with content key.

		Args:
			chapter_id (int): Chapter ID.

		Returns:
			bool: `True` if operation successful..
		"""

		response = self.requestor.post(f"https://{self.source_operator.api_domain}/api/payment/chapter/{chapter_id}/content-key")

		if response.status_code == 400:
			self.update_finances()
			return False

		if not response.ok or not response.json:
			self.source_operator.portals.request_error(response, "Unable unlock chapter with content key.")

		self.__keys -= 1
		self.printer.emit(f"Chapter {chapter_id} unlocked with content key.", origin = "buyer")

		return True
