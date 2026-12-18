import warnings
from typing import TYPE_CHECKING, Literal, override

import dateparser
from pydantic import TypeAdapter

from melon.core import exceptions
from melon.core.base.formats.base_format.branch import Branch
from melon.core.base.formats.base_format.enums import Status
from melon.core.base.formats.manga.chapter import Chapter
from melon.core.base.formats.manga.enums import Type
from melon.core.base.parser.presets import BaseMangaParser
from melon.core.base.parser.structs import AmendResult, Skipped
from melon.core.base.structs.image import ImageData, ImageType
from melon.sdk.html_parser import HyperTextParser

from .models.chapter import ChapterRootModel
from .models.chapters import ChaptersRootModel

if TYPE_CHECKING:
	from collections.abc import Callable
	from datetime import datetime

	from melon.core.html.elements import Paragraph
	from melon.sdk.fetcher import Fetcher

	from . import SourceOperator as SourceOperator
	from .settings.custom import CustomSettingsModel as CustomSettingsModel

class Parser(BaseMangaParser["SourceOperator", "CustomSettingsModel"]):
	"""Parser."""

	@property
	def fetcher(self) -> "Fetcher":
		"""REST fetcher."""

		return self._source_operator.fetcher

	@override
	def _amend(self, branch: Branch, chapter: Chapter) -> AmendResult | None:
		"""
		Amend chapter content.

		Args:
			branch (Branch): Branch.
			chapter (Any): Chapter

		Returns:
			AmendResult | None: Amend result or `None` if success (result will be automatically created based on chapter content).
		"""

		if chapter.ephemeral_data.get("moderated") is False:
			return Skipped("Not moderated.", block_paid_chapters = False)

		chapter.set_slides(self.__get_slides(branch.id, chapter))

	@override
	def _parse(self):
		"""Parse title data without chapters content."""

		data: dict = self.__get_title_data()

		self.title.data.set_id(data["id"])
		self.title.data.set_slug(data["slug_url"]) # Fix for using short slugs.
		self.title.data.set_content_language("rus")
		self.title.data.set_localized_name(data["rus_name"])
		self.title.data.set_eng_name(data["eng_name"])
		self.title.data.set_another_names(data["otherNames"])
		self.title.data.add_another_name(data["name"])
		self.title.data.add_cover(ImageData(data["cover"]["default"], ImageType.Cover))
		self.title.data.add_cover(ImageData(data["cover"]["thumbnail"], ImageType.Cover))

		self.title.data.set_is_licensed(data["is_licensed"])

		self.__get_authors(data)
		self.__get_description(data)
		self.__get_age_limit(data)
		self.__get_type(data)
		self.__get_status(data)
		self.__get_publication_year(data)
		self.__get_classificators(data, "genres")
		self.__get_classificators(data, "tags")
		self.__get_classificators(data, "franchise")

		self.__get_branches()

	def __get_age_limit(self, data: dict):
		"""
		Get age limit.

		Args:
			data (dict): Title data.
		"""

		value: str = data["ageRestriction"]["label"]
		rating_string: str = value.split(" ")[0].replace("+", "").replace("Нет", "")

		if rating_string.isdigit():
			self.title.data.set_age_limit(int(rating_string))

	def __get_authors(self, data: dict):
		"""
		Get authors.

		Args:
			data (dict): Title data.
		"""

		authors: list[str] = [author["name"] for author in data["authors"]]
		self.title.data.set_authors(authors)

	def __get_branches(self):
		"""Получает ветви контента тайтла и устанавливает их."""

		branches: dict[int, Branch] = {}
		response: ChaptersRootModel = self.fetcher.get(
			url = f"https://{self.source_operator.api_domain}/api/manga/{self.title.data.slug}/chapters",
			model = ChaptersRootModel,
			error_message = "Unable to request chapter.",
		)

		for chapter_data in response.data:

			for branch_data in chapter_data.branches:
				original_branch_id: int | None = branch_data.branch_id
				branch_id: int = original_branch_id or int(str(self.title.data.id) + "0")

				if branch_id not in branches.keys():
					branches[branch_id] = Branch(branch_id)

				buffer = Chapter(self, chapter_data.id)
				buffer.set_volume(chapter_data.volume)
				buffer.set_number(chapter_data.number)
				buffer.set_name(chapter_data.name)
				buffer.set_is_paid(bool(branch_data.restricted_view))
				buffer.set_workers(tuple(team.name for team in branch_data.teams))
				buffer.ephemeral_data["moderated"] = False if branch_data.moderation else True

				if self.settings.custom.add_free_publication_date and branch_data.restricted_view:
					buffer.extra_data.set(self.settings.custom.add_free_publication_date, branch_data.restricted_view.expired_at)

				branches[branch_id].add_chapter(buffer)

		self.title.data.set_branches(tuple(branches.values()))

	def __get_description(self, data: dict):
		"""
		Get description.

		Args:
			data (dict): Title data.
		"""

		summary: dict | None = data.get("summary")

		if not summary:
			return

		description_content: list[dict] | None = summary.get("content")

		if not description_content:
			return

		html_parser = HyperTextParser(self.settings.common.pretty)
		paragraphs: list[Paragraph] = []

		for content in description_content:
			elements: list[dict] | None = content.get("content")

			if not elements:
				continue

			for element in elements:
				text: str | None = element.get("text")

				if not text or not text.strip():
					continue

				tag = html_parser.make_tag("p", text)
				paragraphs.extend(html_parser.parse_paragraphs(tag, allow_footnotes = False))

		self.title.data.set_description(paragraphs)

	def __get_classificators(self, data: dict, classificators_type: Literal["franchise", "genres", "tags"]):
		"""
		Get classificators.

		Args:
			data (dict): Title data.
			classificators_type (Literal["franchise", "genres", "tags"]): Classificator type.
		"""

		classificators: list[str] = []

		for classificator_data in data[classificators_type]:
			classificators.append(classificator_data["name"])

		if classificators_type == "franchise" and "Оригинальные работы" in classificators:
			classificators.remove("Оригинальные работы")

		setters: dict[Literal["franchise", "genres", "tags"], Callable] = {
			"franchise": self.title.data.set_franchises,
			"genres": self.title.data.set_genres,
			"tags": self.title.data.set_tags,
		}

		setters[classificators_type](classificators)

	def __get_slides(self, branch_id: int, chapter: Chapter, allow_buy: bool = True) -> tuple[ImageData, ...]:
		"""
		Get slides.

		Args:
			branch_id (int): Branch ID.
			chapter (Chapter): Chapter.
			allow_buy (bool): Condition: allow chapter auto buy.

		Returns:
			tuple[ImageData, ...]: Slides.
		"""

		params: dict[str, float | int | str] = {}

		if chapter.number is not None:
			params["number"] = chapter.number
		else:
			raise exceptions.parsing.ParsingError("Missing chapter number. Unable create request params.")

		if chapter.volume is not None:
			params["volume"] = chapter.volume
		else:
			raise exceptions.parsing.ParsingError("Missing volume. Unable create request params.")

		if branch_id != int(f"{self.title.data.id}0"):
			params["branch_id"] = branch_id

		raw_response = self.requestor.get(
			url = f"https://{self.source_operator.api_domain}/api/manga/{self.title.data.slug}/chapter",
			params = params,
		)

		if not raw_response.ok or not raw_response.json:
			self.portals.request_error(raw_response, "Unable to get chapter content.")

		response = TypeAdapter(ChapterRootModel).validate_python(raw_response.json)
		servers = self.source_operator.get_images_servers()
		images_server: str = tuple(server.domain for server in servers)[0]
		slides: list[ImageData] = []

		if not response.data.pages:

			if allow_buy and self.source_operator.buyer.buy_chapter(response.data):
				return self.__get_slides(branch_id, chapter, allow_buy = False)

			return ()

		for slide_data in response.data.pages:
			url: str = slide_data.url
			url = url.replace(" ", "%20")
			url = f"https://{images_server}{url}"

			image = ImageData(url, ImageType.Slide)
			image.create_resolution(slide_data.width, slide_data.height)

			slides.append(image)

		return tuple(slides)

	def __get_status(self, data: dict):
		"""
		Get status.

		Args:
			data (dict): Title data.
		"""

		determinations: dict[int, Status] = {
			1: Status.ongoing,
			2: Status.completed,
			3: Status.announced,
			4: Status.dropped,
			5: Status.dropped,
		}
		index: int = data["status"]["id"]

		if index in determinations:
			self.title.data.set_status(determinations[index])
		else:
			self.portals.printer.warning(f"Unknown status index: {index}.")

	def __get_title_data(self) -> dict:
		"""
		Get title data.

		Returns:
			dict: Title data.
		"""

		query: tuple[str, ...] = (
			"eng_name",
			"otherNames",
			"summary",
			"releaseDate",
			"caution",
			"genres",
			"tags",
			"franchise",
			"authors",
			"manga_status_id",
			"status_id",
		)

		url: str = f"https://{self.source_operator.api_domain}/api/manga/{self.title.data.slug}?" + "".join(f"fields[]={item}&" for item in query).rstrip("&")
		response = self.requestor.get(url)

		if response.ok and response.json:
			return response.json["data"]

		elif response.status_code == 451:
			self.portals.request_error(response, "Account banned.")

		self.portals.request_error(response, "Unable to request title data.")

	def __get_publication_year(self, data: dict):
		"""
		Get publication year.

		Args:
			data (dict): Title data.
		"""

		raw_publication_date: str | None = data["releaseDateString"]

		if not raw_publication_date:
			return

		with warnings.catch_warnings():
			warnings.filterwarnings(
				"ignore",
				message = r".*/etc/timezone is deprecated.*",
				module = r"tzlocal.*",
			)
			publication_date: datetime | None = dateparser.parse(raw_publication_date)

		if not publication_date:
			return

		self.title.data.set_publication_year(publication_date.year)

	def __get_type(self, data: dict):
		"""
		Get title type.

		Args:
			data (dict): Title data.
		"""

		determinations: dict[str, Type] = {
			"Манга": Type.manga,
			"Манхва": Type.manhwa,
			"Маньхуа": Type.manhua,
			"Руманга": Type.russian_comic,
			"Комикс": Type.western_comic,
			"OEL-манга": Type.oel,
		}
		value: str = data["type"]["label"]

		if value in determinations:
			self.title.data.set_title_type(determinations[value])
		else:
			self.portals.printer.warning(f"Unknown type literal: \"{value}\".")
