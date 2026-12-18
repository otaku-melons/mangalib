from collections.abc import Sequence
from datetime import datetime
from typing import Literal, override

from dublib.web_requestor import WebRequestor
from dublib.web_requestor.config.authorization import Bearer

from melon.core.base.parser.enums import ContentType
from melon.core.base.source_operator import BaseSourceOperator
from melon.sdk.fetcher import Fetcher

from .models.attributes import AttributesRootModel, DataModel
from .modules.buyer import Buyer
from .modules.enums import ImageServerType
from .modules.structs import ImageServerData
from .settings.custom import CustomSettingsModel

class SourceOperator(BaseSourceOperator[CustomSettingsModel]):
	"""Source operator."""

	def get_images_servers(self, server_type: ImageServerType | None = None, site_id: Literal[1, 2, 3, 4] | None = None) -> tuple[ImageServerData, ...]:
		"""
		Получает последовательность доменов серверов изображений.

		:param server_type: Тип сервера изображений. По умолчанию определяется настройками парсера.
		:type server_type: ImageServerType | None
		:param site_id: ID сайта, для которого запрашиваются домены серверов. По умолчанию определяется на основе манифеста.
		:type site_id: Literal[1, 2, 3, 4] | None
		:return: Последовательность данных доменов.
		:rtype: tuple[ImageServerData, ...]
		"""

		if server_type is None: server_type = self.settings.custom.images_server
		if site_id is None: site_id = self.site_id

		url: str = f"https://{self.api_domain}/api/constants?fields[]=imageServers"
		response = self.requestor.get(url)

		if not response.ok or not response.json:
			self.portals.request_error(response, "Unable to request site constants.")

		data: dict = response.json["data"]
		servers_data: list[dict] = data["imageServers"]
		servers: list[ImageServerData] = []

		for server_data in servers_data:
			domain: str = server_data["url"]
			domain = domain.replace("https://", "")

			servers.append(ImageServerData(
				server_type = ImageServerType(server_data["id"]),
				label = server_data["label"],
				domain = domain,
				sites = tuple(server_data["site_ids"]),
			))


		servers = list(filter(lambda server: server.server_type is server_type, servers))
		servers = list(filter(lambda server: site_id in server.sites, servers))

		return tuple(servers)

	def get_site_id(self, site: str | None = None) -> Literal[1, 2, 3, 4] | None:
		"""
		Определяет целочисленный идентификатор сайта.

		:param site: Домен сайта (по умолчанию берётся из манифеста).
		:type site: str
		:return: ID сайта или `None` при невозможности определения.
		:rtype: Literal[1, 2, 3, 4] | None
		"""

		if not site:
			site = self.domain

		for domain in self.__sites:
			if domain in site:
				return self.__sites[domain]

		return None

	@property
	def api_domain(self) -> str:
		"""API domain."""

		if self.__site_id in (2, 4):
			return "hapi.hentaicdn.org"

		return "api.cdnlibs.org"

	@property
	def buyer(self) -> Buyer:
		"""Chapters buyer."""

		return self.__buyer

	@property
	def fetcher(self) -> Fetcher:
		"""REST fetcher."""

		return self.__fetcher

	@property
	def site_id(self) -> Literal[1, 2, 3, 4] | None:
		"""Site ID."""

		return self.__site_id

	@override
	def _authorize(self):
		"""
		It is executed after `_initialize_requestor()` and wrapped to catch `TokenExpiredError` exceptions.

		Used to set up authorization based on the _Authorization_ header.
		"""

		Token: str | None = self.settings.custom.token
		if not Token: return

		Authorizator = Bearer()
		Authorizator.set_jwt(Token)
		self.requestor.config.headers.authorization.set_authorization_method(Authorizator)

	@override
	def _collect_slugs(self, period: int | None = None, filters: str | None = None, pages: int | None = None) -> Sequence[str]:
		"""
		Collect slugs by parameters.

		Args:
			period (int | None): Period in hours.
			filters (str | None): Filters, specified by parser.
			pages (int | None, optional): Catalog pages count.

		Returns:
			Sequence[str]: Collected slugs.
		"""

		Updates = []
		IsUpdatePeriodOut = False
		Page = 1
		Period = period or 24
		UpdatesCount = 0

		CurrentDate = datetime.now()

		while not IsUpdatePeriodOut:
			Response = self.requestor.get(f"https://{self.api_domain}/api/latest-updates?page={Page}")

			if Response.ok and Response.json:
				UpdatesPage = Response.json["data"]

				for UpdateNote in UpdatesPage:
					Delta = CurrentDate - self.__string_to_date(
						UpdateNote["last_item_at"],
					)

					if Delta.total_seconds() / 3600 <= Period:
						Updates.append(UpdateNote["slug_url"])
						UpdatesCount += 1

					else:
						IsUpdatePeriodOut = True

			else:
				IsUpdatePeriodOut = True
				self.portals.request_error(Response, f"Unable to request updates page {Page}.")

			if not IsUpdatePeriodOut:
				self.portals.collect_progress_by_page(Page)
				Page += 1

			if Page == pages: break

		return Updates

	@override
	def _export_custom_settings_model(self) -> type[CustomSettingsModel]:
		"""
		Export custom parser settings [pydantic](https://github.com/pydantic/pydantic) model.

		Returns:
			type[CustomSettingsModel]: Custom parser settings model.
		"""

		return CustomSettingsModel

	@override
	def _export_domain(self) -> str:
		"""Export source domain."""

		return "mangalib.me"

	@override
	def _get_content_type_by_slug(self, slug: str) -> ContentType:
		"""
		Get content type by title slug.

		Args:
			slug (str): Title slug.

		Returns:
			ContentType: Content type.
		"""

		return ContentType.Manga

	@override
	def _get_genres(self) -> "Sequence[str]":
		"""
		Get source genres.

		Returns:
			Sequence[str]: Source genres.
		"""

		return tuple(item.name for item in self.__request_attributes().genres)

	@override
	def _get_tags(self) -> "Sequence[str]":
		"""
		Get source tags.

		Returns:
			Sequence[str]: Source tags.
		"""

		return tuple(item.name for item in self.__request_attributes().tags)

	@override
	def _initialize_requestor(self) -> WebRequestor:
		"""
		Initialize requests operator.

		Returns:
			WebRequestor: Requests operator.
		"""

		requestor: WebRequestor = super()._initialize_requestor()
		requestor.config.headers.add("site-id", 1)

		return requestor

	@override
	def _is_title_exists(self, slug: str) -> bool | None:
		"""
		Check is title exists.

		Args:
			slug (str): Title slug.

		Returns:
			bool | None: Title existing status or `None` if unable check.
		"""

		Response = self.requestor.get(f"https://{self.api_domain}/api/manga/{slug}")

		if Response.ok: return True
		if Response.status_code == 404: return False

		return None

	@override
	def _extract_slug_from_string(self, string: str) -> str | None:
		"""
		Extract title slug from string.

		Args:
			string (str): String data.

		Returns:
			str | None: Title slug.
		"""

		string = string.split("?")[0]
		string = string.split("/")[-1]

		return string

	@override
	def _post_init(self):
		"""Execute after instance initialization."""

		self.__sites: dict[str, Literal[1, 2, 3, 4]] = {
			"mangalib.me": 1,
			"slashlib.me": 2,
			"v2.shlib.life": 2,
			"hentailib.me": 4,
		}
		self.__site_id: Literal[1, 2, 3, 4] | None = self.get_site_id()

		self.__fetcher: Fetcher = Fetcher(self)
		self.__attributes_cache: DataModel | None = None
		self.__buyer: Buyer = Buyer(self)

	@override
	def _post_mirror_changing(self, mirror: str | None):
		"""
		Execute after mirror changing.

		Args:
			mirror (str | None): Mirror domain.
		"""

		self.__site_id = self.get_site_id(mirror)

		if self.__site_id:

			if self.__site_id in (2, 4) and not self.settings.custom.token:
				self.portals.authorization_required(f"Domain \"{mirror}\" requires authorization.")

			self.requestor.config.headers.set("site-id", self.__site_id)
		else:
			self.requestor.config.headers.remove("site-id")

	def __request_attributes(self) -> DataModel:
		"""
		Request source attributes.

		Returns:
			DataModel: Attributes data
		"""

		if self.__attributes_cache:
			return self.__attributes_cache

		return self.fetcher.get(
			f"https://{self.api_domain}/api/constants?fields[0]=genres&fields[1]=tags",
			params = {"fields[0]": "genres"},
			model = AttributesRootModel,
			error_message = "Unable to request attributes.",
		).data

	def __string_to_date(self, date_str: str) -> datetime:
		"""
		Парсит строковое представление даты и времени **MangaLib** в объект.

		:param date_str: Строка с датой и временем.
		:type date_str: str
		:return: Объектное представление даты и времени.
		:rtype: datetime
		"""

		pattern: str = "%Y-%m-%dT%H:%M:%S.%fZ"

		return datetime.strptime(date_str, pattern)
