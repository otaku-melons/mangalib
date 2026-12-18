from typing import TYPE_CHECKING

from dublib.functions.filesystem import text

from ..models.chapter import ChapterContentModel
from ..models.user import UserRootModel

if TYPE_CHECKING:
	from pathlib import Path

	from dublib.web_requestor import WebRequestor

	from melon.core.system_objects.printer import Printer
	from melon.sdk.fetcher import Fetcher

	from .. import SourceOperator

class Buyer:
	"""Chapters buyer."""

	def __init__(self, source_operator: "SourceOperator"):
		"""
		Chapters buyer.

		Args:
			source_operator (SourceOperator): Source operator.
		"""

		self.__source_operator: SourceOperator = source_operator

		self.__filters: tuple[int, ...] | None = self.__load_filters()
		self.__coins: int = 0
		self.__keys: int = 0

		self.__is_finances_updated: bool = False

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

		if chapter.restricted_view.can_open_with_content_key and self.__keys:
			return self.__unlock_chapter_with_key(chapter.id)

		elif chapter.restricted_view.price:
			price: int = chapter.restricted_view.price
			max_price: int | None = self.source_operator.settings.custom.auto_buy.max_price

			if max_price and price > max_price:
				self.source_operator.portals.printer.emit(f"Chapter {chapter.id} is too expensive ({price} coins).", origin = "buyer")
				return False

			if self.__coins < price:
				self.source_operator.portals.printer.warning("There aren’t enough coins to buy chapter.", origin = "buyer")
				return False

			return self.__buy_chapter(chapter.id, chapter.restricted_view.price)

		return False

	def update_finances(self) -> None:
		"""Update user finances if token available."""

		if not self.source_operator.settings.custom.token:
			return

		response = self.fetcher.get(
			url = f"https://{self.source_operator.api_domain}/api/auth/me",
			model = UserRootModel,
			error_message = "Unable request account finances.",
		)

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
