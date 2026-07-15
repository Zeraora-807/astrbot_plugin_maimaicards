# libraries/maimaidx_maij_api.py
from typing import Any, Dict, Optional

import aiohttp
from astrbot.api import logger


class MaiJAPI:
    BASE_URL = "https://api.argonariod.tech/maij"
    CITY = "安徽省合肥市"

    def __init__(self):
        self.token: Optional[str] = None

    def set_token(self, token: str):
        self.token = token
        logger.info("查卡器 API token 已设置")

    def _get_headers(self) -> dict:
        return {"X-MaiJ-Token": self.token} if self.token else {}

    async def _request_json(self, method: str, url: str, **kwargs):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(method, url, headers=self._get_headers(), **kwargs) as resp:
                    if resp.status == 200:
                        return await resp.json()
                    logger.error(f"MaiJ API 请求失败: {method} {url} status={resp.status}")
                    return None
        except Exception as e:
            logger.error(f"MaiJ API 请求异常: {e}")
            return None

    async def _request_text(self, method: str, url: str, **kwargs):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(method, url, headers=self._get_headers(), **kwargs) as resp:
                    if resp.status == 200:
                        return await resp.text()
                    logger.error(f"MaiJ API 请求失败: {method} {url} status={resp.status}")
                    return None
        except Exception as e:
            logger.error(f"MaiJ API 请求异常: {e}")
            return None

    async def update_card_count(
        self,
        place_name: str,
        uploader_id: int,
        uploader_group_id: int,
        update_expression: str,
    ) -> Optional[Dict[str, Any]]:
        url = f"{self.BASE_URL}/place/{self.CITY}/{place_name}"
        data = {
            "uploaderId": uploader_id,
            "uploaderGroupId": uploader_group_id,
            "updateExpression": update_expression,
        }
        return await self._request_json("PUT", url, json=data)

    async def get_place(self, place_name: str, query_type: str = "common") -> Optional[Dict[str, Any]]:
        url = f"{self.BASE_URL}/place/{self.CITY}/{place_name}"
        return await self._request_json("GET", url, params={"queryType": query_type})

    async def add_announcement(
        self,
        place_name: str,
        uploader_id: int,
        uploader_group_id: int,
        content: str,
    ) -> Optional[Dict[str, Any]]:
        url = f"{self.BASE_URL}/place/{self.CITY}/{place_name}/announcement"
        data = {"uploaderId": uploader_id, "uploaderGroupId": uploader_group_id, "content": content}
        return await self._request_json("POST", url, json=data)

    async def renew_announcement(self, place_name: str, announcement_id: int) -> Optional[Dict[str, Any]]:
        url = f"{self.BASE_URL}/place/{self.CITY}/{place_name}/announcement/{announcement_id}/renewal"
        return await self._request_json("POST", url)

    async def get_city_card(self) -> Optional[Dict[str, Any]]:
        url = f"{self.BASE_URL}/city/{self.CITY}/card"
        return await self._request_json("GET", url)

    async def get_place_stats(self, place_name: str) -> Optional[Dict[str, Any]]:
        url = f"{self.BASE_URL}/stat/{self.CITY}/{place_name}"
        return await self._request_json("GET", url)

    async def get_stats_html(self, place_name: str, echarts_src_url: str = None) -> Optional[str]:
        url = f"{self.BASE_URL}/render/{self.CITY}/{place_name}"
        params = {"echartsSrcUrl": echarts_src_url} if echarts_src_url else None
        return await self._request_text("GET", url, params=params)


maij_api = MaiJAPI()
