# command/mai_subway.py
import asyncio
import os
import re
from datetime import datetime

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent

from .. import get_botname
from ..libraries.maimaidx_maij_api import maij_api
from ..libraries.maimaidx_subway import subway
from ..libraries.playwright_renderer import renderer
from ..libraries.template_renderer import render_template


async def delayed_cleanup(path: str, delay: float = 5.0):
    await asyncio.sleep(delay)
    try:
        os.unlink(path)
    except OSError:
        pass


async def subway_line_handler(event: AstrMessageEvent):
    match = re.match(r"^地铁\s+(.+)$", event.message_str.strip())
    if not match:
        yield event.plain_result("格式：地铁 1号线 或 地铁 1")
        return

    line_input = match.group(1).strip()
    line_data = subway.get_line(line_input)
    if not line_data:
        yield event.plain_result(f"未找到地铁线路『{line_input}』")
        return

    line_name = line_data.get("line_name")
    stations_data = line_data.get("stations", [])
    if not stations_data:
        yield event.plain_result(f"{line_name} 暂无站点数据")
        return

    result = await maij_api.get_city_card()
    if not result:
        yield event.plain_result("获取机厅数据失败")
        return

    place_map = {
        place["name"]: {
            "count": place["cardCount"],
            "announcement": place["announcements"][0]["content"] if place.get("announcements") else None,
        }
        for place in result.get("updatedPlaces", [])
    }

    stations = []
    for station in stations_data:
        station_name = station.get("name", "")
        station_places = []

        for manual_place in station.get("places", []):
            place_name = manual_place.get("name")
            if place_name in place_map:
                station_places.append(
                    {
                        "name": place_name,
                        "count": place_map[place_name]["count"],
                        "announcement": place_map[place_name]["announcement"],
                    }
                )

        for place_name, info in place_map.items():
            if station_name in place_name and not any(p["name"] == place_name for p in station_places):
                station_places.append(
                    {
                        "name": place_name,
                        "count": info["count"],
                        "announcement": info["announcement"],
                    }
                )

        station_places.sort(key=lambda x: x["count"], reverse=True)
        stations.append(
            {
                "name": station_name,
                "name_en": station.get("name_en", ""),
                "interchange": station.get("interchange", []),
                "places": station_places,
            }
        )

    data = {
        "line_name": line_name,
        "line_color": subway.get_line_color(line_name),
        "update_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "stations": stations,
        "total_places": sum(1 for station in stations if station["places"]),
        "botname": get_botname(),
    }

    try:
        img_path = await renderer.render_html(render_template("subway_line.html", data), width=700)
        yield event.image_result(img_path)
        asyncio.create_task(delayed_cleanup(img_path))
    except Exception as e:
        logger.error(f"生成地铁线路图失败: {e}")
        yield event.plain_result(f"生成图片失败，请稍后再试\n错误: {e}")
