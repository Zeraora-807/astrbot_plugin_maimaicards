# libraries/maimaidx_maij_api.py
import asyncio
from typing import Any, Dict, Optional
from urllib.parse import quote

import aiohttp
from astrbot.api import logger


class MaiJAPIError(RuntimeError):
    """MaiJ API 返回的可展示错误。"""

    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        code: Optional[int] = None,
    ):
        super().__init__(message)
        self.status = status
        self.code = code

    def user_message(self) -> str:
        if self.code == 300 or self.status == 401:
            return "MaiJ API Token 未配置或无效，请联系 Bot 管理员"
        if self.code == 301 or self.status == 403:
            return "当前 MaiJ API Token 无权访问合肥地区数据"
        if self.code == 104 or self.status == 404:
            return "未找到对应的机厅或公告"
        if self.code == 105:
            return "该名称匹配到多个机厅，请使用更完整的机厅名"
        if self.status:
            return f"MaiJ API 请求失败（HTTP {self.status}）"
        return "无法连接 MaiJ API，请稍后再试"


class MaiJAPI:
    BASE_URL = "https://api.argonariod.tech/maij"
    CITY = "安徽省合肥市"

    def __init__(self):
        self.token: Optional[str] = None
        self._session: aiohttp.ClientSession | None = None

    def _get_session(self) -> aiohttp.ClientSession:
        # No await between checking and assigning, even on concurrent first use.
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(limit=8),
                timeout=aiohttp.ClientTimeout(total=20),
                cookie_jar=aiohttp.DummyCookieJar(),
            )
        return self._session

    async def close(self):
        session, self._session = self._session, None
        self.token = None
        if session is not None:
            await session.close()

    def set_token(self, token: str):
        self.token = token.strip() or None

    def _get_headers(self) -> dict:
        return {"X-MaiJ-Token": self.token} if self.token else {}

    def _url(self, *parts: object) -> str:
        encoded = "/".join(quote(str(part), safe="") for part in parts)
        return f"{self.BASE_URL}/{encoded}"

    async def _request(self, method: str, url: str, *, text: bool = False, **kwargs):
        if not self.token:
            raise MaiJAPIError("MaiJ API token is not configured", status=401, code=300)

        session = self._get_session()
        headers = self._get_headers()
        if method != "GET":
            # aiohttp can retry PUT after a disconnect. A relative count update
            # such as "+1" is not idempotent, even though the API uses PUT.
            attempted = False

            async def send_once(request, handler):
                nonlocal attempted
                if attempted:
                    raise MaiJAPIError("MaiJ write outcome unknown")
                attempted = True
                return await handler(request)

            kwargs["middlewares"] = (send_once,)

        try:
            async with asyncio.timeout(20):
                for attempt in range(2):
                    async with session.request(
                        method, url, headers=headers, allow_redirects=False, **kwargs
                    ) as resp:
                        if 200 <= resp.status < 300:
                            if text:
                                return await resp.text()
                            try:
                                return await resp.json()
                            except (aiohttp.ContentTypeError, ValueError) as exc:
                                raise MaiJAPIError(
                                    "MaiJ API returned invalid JSON", status=resp.status
                                ) from exc

                        if method != "GET" or attempt or resp.status not in {502, 503, 504}:
                            try:
                                payload = await resp.json()
                            except (aiohttp.ContentTypeError, ValueError):
                                payload = None
                            error = payload if isinstance(payload, dict) else {}
                            code = error.get("code")
                            logger.error(f"MaiJ {method} failed: HTTP {resp.status}, code={code}")
                            raise MaiJAPIError(
                                str(error.get("message") or f"HTTP {resp.status}"),
                                status=resp.status, code=code,
                            )
                    await asyncio.sleep(0.2)
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            logger.error(f"MaiJ {method} failed: {type(exc).__name__}")
            raise MaiJAPIError(str(exc)) from exc

    async def update_card_count(
        self,
        place_name: str,
        uploader_id: int,
        uploader_group_id: int,
        update_expression: str,
    ) -> Optional[Dict[str, Any]]:
        url = self._url("place", self.CITY, place_name)
        data = {
            "uploaderId": uploader_id,
            "uploaderGroupId": uploader_group_id,
            "updateExpression": update_expression,
        }
        return await self._request("PUT", url, json=data)

    async def get_place(self, place_name: str, query_type: str = "common") -> Optional[Dict[str, Any]]:
        url = self._url("place", self.CITY, place_name)
        return await self._request("GET", url, params={"queryType": query_type})

    async def add_announcement(
        self,
        place_name: str,
        uploader_id: int,
        uploader_group_id: int,
        content: str,
    ) -> Optional[Dict[str, Any]]:
        url = self._url("place", self.CITY, place_name, "announcement", "v2")
        data = {
            "content": content,
            "operator": {
                "operatorId": uploader_id,
                "operatorGroupId": uploader_group_id,
            },
        }
        return await self._request("POST", url, json=data)

    async def renew_announcement(
        self,
        place_name: str,
        announcement_id: int,
        operator_id: int,
        operator_group_id: int,
    ) -> Optional[Dict[str, Any]]:
        url = self._url(
            "place",
            self.CITY,
            place_name,
            "announcement",
            "v2",
            announcement_id,
        )
        data = {
            "operateType": "RENEWAL",
            "operator": {
                "operatorId": operator_id,
                "operatorGroupId": operator_group_id,
            },
        }
        return await self._request("PUT", url, json=data)

    async def get_city_card(self) -> Optional[Dict[str, Any]]:
        url = self._url("city", self.CITY, "card")
        return await self._request("GET", url)

    async def get_place_stats(self, place_name: str) -> Optional[Dict[str, Any]]:
        url = self._url("stat", self.CITY, place_name)
        return await self._request("GET", url)

    async def get_stats_html(self, place_name: str, echarts_src_url: str = None) -> Optional[str]:
        url = self._url("stat", self.CITY, place_name, "render")
        params = {"echartsSrcUrl": echarts_src_url} if echarts_src_url else None
        return await self._request("GET", url, text=True, params=params)


maij_api = MaiJAPI()
