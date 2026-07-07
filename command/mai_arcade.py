# command/mai_arcade.py
import asyncio
import os
import re
from datetime import datetime

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent

from .. import get_botname, log
from ..libraries.maimaidx_maij_api import maij_api
from ..libraries.playwright_renderer import renderer
from ..libraries.template_renderer import render_template


def get_time_color(update_time: str, min_time: datetime, max_time: datetime) -> str:
    dt = datetime.fromisoformat(update_time.replace("T", " ").replace("Z", ""))
    ratio = 0.5 if max_time == min_time else (dt - min_time) / (max_time - min_time)
    r = int(255 * ratio)
    b = int(255 * (1 - ratio))
    return f"rgb({r}, 0, {b})"


def get_count_class(card_count: int) -> str:
    if card_count >= 12:
        return "count-purple"
    if card_count >= 8:
        return "count-red"
    if card_count >= 4:
        return "count-yellow"
    return "count-green"


async def delayed_cleanup(path: str, delay: float = 5.0):
    await asyncio.sleep(delay)
    try:
        os.unlink(path)
    except OSError:
        pass


def _normalize_expression(expr: str) -> str:
    return expr.replace("＋", "+").replace("＝", "=").replace("－", "-").replace(" ", "")


async def arcade_person_handler(event: AstrMessageEvent):
    group_id = event.message_obj.group_id
    if not group_id:
        yield event.plain_result("排卡功能仅在群聊中可用")
        return

    match = re.match(r"^([^\s]+)((([+＋=＝\-－]\s?\d+)\s?卡?)|(\+\+|--)\s?)$", event.message_str.strip())
    if not match:
        yield event.plain_result("格式错误。示例：泛时空 +2 或 泛时空 ++")
        return

    place_name = match.group(1).strip()
    if match.group(3):
        expr = _normalize_expression(match.group(3))
    elif match.group(5):
        expr = "+1" if match.group(5) == "++" else "-1"
    else:
        yield event.plain_result("格式错误。示例：泛时空 +2")
        return

    result = await maij_api.update_card_count(
        place_name=place_name,
        uploader_id=int(event.get_sender_id()),
        uploader_group_id=int(group_id),
        update_expression=expr,
    )

    if result:
        msg = f"{result['name']} 当前人数: {result['cardCount']} 人"
        for ann in result.get("announcements", []):
            msg += f"\n{ann['content']}"
        yield event.plain_result(msg)
    else:
        log.warning(f"未找到机厅 {place_name}")


async def arcade_person_implicit_handler(event: AstrMessageEvent):
    group_id = event.message_obj.group_id
    if not group_id:
        yield event.plain_result("排卡功能仅在群聊中可用")
        return

    match = re.match(r"^([^\s]+)\s?(\d+)\s?卡?$", event.message_str.strip())
    if not match:
        yield event.plain_result("格式错误。示例：泛时空 3")
        return

    result = await maij_api.update_card_count(
        place_name=match.group(1).strip(),
        uploader_id=int(event.get_sender_id()),
        uploader_group_id=int(group_id),
        update_expression=f"={match.group(2)}",
    )

    if result:
        msg = f"{result['name']} 当前人数: {result['cardCount']} 人"
        for ann in result.get("announcements", []):
            msg += f"\n{ann['content']}"
        yield event.plain_result(msg)
    else:
        log.warning(f"未找到机厅 {match.group(1).strip()}")


async def arcade_query_handler(event: AstrMessageEvent):
    message_str = event.message_str.strip()
    match = re.match(r"^([^\s]+)(几人|几卡|j)$|^查询\s+([^\s]+)$", message_str)
    if not match:
        yield event.plain_result("格式：泛时空几人 / 查询 泛时空")
        return

    place_name = (match.group(1) or match.group(3) or "").strip()
    if not place_name:
        yield event.plain_result("请指定机厅名")
        return

    result = await maij_api.get_place(place_name, "common")
    if not result:
        log.warning(f"未找到机厅 {place_name}")
        return

    mai_count = 0
    chu_count = 0
    for game in result.get("placeGames", []):
        game_name = game.get("game", {}).get("name", "")
        if game_name == "舞萌":
            mai_count = game.get("cardCount", 0)
        elif game_name == "中二节奏":
            chu_count = game.get("cardCount", 0)

    data = {
        "place_name": result["name"],
        "mai_count": mai_count,
        "chu_count": chu_count,
        "total_count": result["cardCount"],
        "update_time": result["updateTime"][:16].replace("T", " "),
        "announcements": [
            {"content": ann["content"], "expire_time": ann["expireTime"][:10]}
            for ann in result.get("announcements", [])
        ],
        "botname": get_botname(),
    }

    img_path = await renderer.render_html(render_template("arcade.html", data), width=500)
    yield event.image_result(img_path)
    asyncio.create_task(delayed_cleanup(img_path))


async def city_ranking_handler(event: AstrMessageEvent):
    if not re.match(r"^(机厅几人|机厅列表|jtj|jtlb)$", event.message_str.strip()):
        yield event.plain_result("格式：机厅几人 / jtj / 机厅列表")
        return

    result = await maij_api.get_city_card()
    if not result:
        yield event.plain_result("获取机厅数据失败")
        return

    updated = result.get("updatedPlaces", [])
    if not updated:
        yield event.plain_result("暂无机厅数据")
        return

    now = datetime.now()
    times = []
    for place in updated:
        try:
            times.append(datetime.fromisoformat(place["updateTime"].replace("T", " ").replace("Z", "")))
        except Exception:
            times.append(now)

    min_time = min(times) if times else now
    max_time = max(times) if times else now
    places_data = [
        {
            "name": place["name"],
            "cardCount": place["cardCount"],
            "update_time_short": place["updateTime"][5:16].replace("T", " "),
            "time_color": get_time_color(place["updateTime"], min_time, max_time),
            "count_class": get_count_class(place["cardCount"]),
        }
        for place in updated
    ]
    places_data.sort(key=lambda x: x["cardCount"])

    html = render_template(
        "ranking.html",
        {
            "places": places_data,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "botname": get_botname(),
        },
    )

    try:
        img_path = await renderer.render_html(html, width=760)
        yield event.image_result(img_path)
        asyncio.create_task(delayed_cleanup(img_path))
    except Exception as e:
        logger.error(f"生成图片失败: {e}")
        lines = ["合肥机厅人数排行"]
        for i, place in enumerate(places_data[:15], 1):
            lines.append(f"{i}. {place['name']} - {place['cardCount']}人 (更新于 {place['update_time_short']})")
        yield event.plain_result("\n".join(lines))


async def city_announcements_handler(event: AstrMessageEvent):
    result = await maij_api.get_city_card()
    if not result:
        yield event.plain_result("获取数据失败")
        return

    announcements = []
    for place in result.get("updatedPlaces", []):
        if place.get("announcements"):
            announcements.append(place)
    for place in result.get("nonUpdatedPlacesWithAnnouncements", []):
        if place.get("announcements"):
            announcements.append(place)

    if not announcements:
        yield event.plain_result("暂无公告")
        return

    msg = "合肥机厅公告\n"
    for place in announcements:
        msg += f"{place['name']}\n"
        for _ in place.get("announcements", []):
            msg += f"有公告（发送『查询 {place['name']}』查看）\n"
        msg += "\n"
    yield event.plain_result(msg)


async def add_announcement_handler(event: AstrMessageEvent):
    group_id = event.message_obj.group_id
    if not group_id:
        yield event.plain_result("公告功能仅在群聊中可用")
        return

    match = re.match(r"^公告\s+(.+?)\s+(.+)$", event.message_str.strip())
    if not match:
        yield event.plain_result("格式错误。示例：公告 大唐 1p坏了，只能单刷")
        return

    place_name = match.group(1).strip()
    content = match.group(2).strip()
    if len(content) > 200:
        yield event.plain_result("公告内容不能超过 200 字")
        return

    result = await maij_api.add_announcement(
        place_name=place_name,
        uploader_id=int(event.get_sender_id()),
        uploader_group_id=int(group_id),
        content=content,
    )

    if result:
        expire_time = result.get("expireTime", "7天后")
        yield event.plain_result(f"已为『{result['place']['name']}』发布公告\n{content}\n有效期至: {expire_time[:10]}")
    else:
        yield event.plain_result(f"发布失败，未找到机厅『{place_name}』")


async def renew_announcement_handler(event: AstrMessageEvent):
    group_id = event.message_obj.group_id
    if not group_id:
        yield event.plain_result("续期功能仅在群聊中可用")
        return

    match = re.match(r"^续期\s+(.+?)\s+(\d+)$", event.message_str.strip())
    if not match:
        yield event.plain_result("格式错误，示例：续期 泛时空 114514")
        return

    result = await maij_api.renew_announcement(match.group(1).strip(), int(match.group(2)))
    if result:
        yield event.plain_result(f"公告已续期一周\n{result['content']}\n新过期时间: {result['expireTime'][:10]}")
    else:
        yield event.plain_result("续期失败，请检查机厅名和公告 ID")


async def place_stats_handler(event: AstrMessageEvent):
    match = re.match(r"^统计\s+(.+)$", event.message_str.strip())
    if not match:
        yield event.plain_result("格式：统计 机厅名")
        return

    place_name = match.group(1).strip()
    result = await maij_api.get_place_stats(place_name)
    if not result or not result.get("data"):
        yield event.plain_result(f"暂无『{place_name}』的统计数据")
        return

    data = result["data"]
    data.sort(key=lambda x: x["time"], reverse=True)
    msg = f"{result['placeName']} 最近一周人数趋势\n"
    for item in data[:10]:
        time_str = item["time"][5:16]
        cnt = float(item["cnt"])
        bar_len = min(int(cnt), 15)
        bar = "■" * bar_len + "□" * (15 - bar_len)
        msg += f"{time_str} {bar} {cnt:.1f}人\n"
    msg += "\n发送『趋势 机厅名』查看图表"
    yield event.plain_result(msg)


async def place_trend_handler(event: AstrMessageEvent):
    match = re.match(r"^(趋势|trend)\s+(.+)$", event.message_str.strip(), re.IGNORECASE)
    if not match:
        yield event.plain_result("格式：趋势 机厅名 或 trend 机厅名")
        return

    place_name = match.group(2).strip()
    html = await maij_api.get_stats_html(place_name)
    if not html:
        yield event.plain_result(f"无法生成『{place_name}』的趋势图")
        return

    try:
        img_path = await renderer.render_html(html, width=1200)
        yield event.image_result(img_path)
        asyncio.create_task(delayed_cleanup(img_path))
    except Exception as e:
        logger.error(f"渲染图表失败: {e}")
        yield event.plain_result("生成图表失败，请稍后再试")
