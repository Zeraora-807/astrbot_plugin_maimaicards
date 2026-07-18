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

    def set_token(self, token: str):
        self.token = token.strip() or None

    def _get_headers(self) -> dict:
        return {"X-MaiJ-Token": self.token} if self.token else {}

    def _url(self, *parts: object) -> str:
        encoded = "/".join(quote(str(part), safe="") for part in parts)
        return f"{self.BASE_URL}/{encoded}"

    async def _request_json(self, method: str, url: str, **kwargs):
        if not self.token:
            raise MaiJAPIError("MaiJ API token is not configured", status=401, code=300)

        try:
            timeout = aiohttp.ClientTimeout(total=20)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.request(method, url, headers=self._get_headers(), **kwargs) as resp:
                    if 200 <= resp.status < 300:
                        try:
                            return await resp.json()
                        except (aiohttp.ContentTypeError, ValueError) as exc:
                            raise MaiJAPIError(
                                "MaiJ API returned invalid JSON",
                                status=resp.status,
                            ) from exc

                    code = None
                    message = ""
                    try:
                        payload = await resp.json()
                        code = payload.get("code")
                        message = str(payload.get("message", ""))
                    except (aiohttp.ContentTypeError, ValueError):
                        message = await resp.text()

                    logger.error(
                        f"MaiJ API 请求失败: {method} {url} "
                        f"status={resp.status} code={code} message={message}"
                    )
                    raise MaiJAPIError(message, status=resp.status, code=code)
        except MaiJAPIError:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            logger.error(f"MaiJ API 请求异常: {exc}")
            raise MaiJAPIError(str(exc)) from exc

    async def _request_text(self, method: str, url: str, **kwargs):
        if not self.token:
            raise MaiJAPIError("MaiJ API token is not configured", status=401, code=300)

        try:
            timeout = aiohttp.ClientTimeout(total=20)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.request(method, url, headers=self._get_headers(), **kwargs) as resp:
                    if 200 <= resp.status < 300:
                        return await resp.text()

                    code = None
                    message = await resp.text()
                    try:
                        payload = await resp.json()
                        code = payload.get("code")
                        message = str(payload.get("message", message))
                    except (aiohttp.ContentTypeError, ValueError):
                        pass

                    logger.error(
                        f"MaiJ API 请求失败: {method} {url} "
                        f"status={resp.status} code={code} message={message}"
                    )
                    raise MaiJAPIError(message, status=resp.status, code=code)
        except MaiJAPIError:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            logger.error(f"MaiJ API 请求异常: {exc}")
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
        return await self._request_json("PUT", url, json=data)

    async def get_place(self, place_name: str, query_type: str = "common") -> Optional[Dict[str, Any]]:
        url = self._url("place", self.CITY, place_name)
        return await self._request_json("GET", url, params={"queryType": query_type})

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
        return await self._request_json("POST", url, json=data)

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
        return await self._request_json("PUT", url, json=data)

    async def get_city_card(self) -> Optional[Dict[str, Any]]:
        url = self._url("city", self.CITY, "card")
        return await self._request_json("GET", url)

    async def get_place_stats(self, place_name: str) -> Optional[Dict[str, Any]]:
        url = self._url("stat", self.CITY, place_name)
        return await self._request_json("GET", url)

    async def get_stats_html(self, place_name: str, echarts_src_url: str = None) -> Optional[str]:
        url = self._url("stat", self.CITY, place_name, "render")
        params = {"echartsSrcUrl": echarts_src_url} if echarts_src_url else None
        return await self._request_text("GET", url, params=params)


maij_api = MaiJAPI()
