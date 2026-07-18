# command/mai_arcade.py
import asyncio
import os
import re
from datetime import datetime

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent

from .. import get_botname, log
from ..libraries.maimaidx_maij_api import MaiJAPIError, maij_api
from ..libraries.playwright_renderer import renderer
from ..libraries.stats_presenter import prepare_stats_data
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


def _message_text(event: AstrMessageEvent) -> str:
    return event.message_str.strip().removeprefix("/").strip()


def _announcement_content(announcement: object) -> str | None:
    if not isinstance(announcement, dict):
        return None
    content = announcement.get("content")
    return str(content) if content else None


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

    try:
        result = await maij_api.update_card_count(
            place_name=place_name,
            uploader_id=int(event.get_sender_id()),
            uploader_group_id=int(group_id),
            update_expression=expr,
        )
    except MaiJAPIError as exc:
        log.debug(
            f"排卡更新未成功，静默忽略: "
            f"place={place_name} code={exc.code} status={exc.status}"
        )
        return

    if result:
        msg = f"{result['name']} 当前人数: {result['cardCount']} 人"
        for ann in result.get("announcements", []):
            content = _announcement_content(ann)
            if content:
                msg += f"\n{content}"
        yield event.plain_result(msg)
    else:
        log.warning(f"未找到机厅 {place_name}")


async def arcade_person_implicit_handler(event: AstrMessageEvent):
    group_id = event.message_obj.group_id
    if not group_id:
        return

    match = re.match(
        r"^(?!地铁\s+)(?![\d\s]+卡?$)([^\s]+)\s?(\d+)\s?卡?$",
        event.message_str.strip(),
    )
    if not match:
        return

    try:
        result = await maij_api.update_card_count(
            place_name=match.group(1).strip(),
            uploader_id=int(event.get_sender_id()),
            uploader_group_id=int(group_id),
            update_expression=f"={match.group(2)}",
        )
    except MaiJAPIError as exc:
        log.debug(
            f"隐式排卡未成功，静默忽略: "
            f"place={match.group(1).strip()} code={exc.code} status={exc.status}"
        )
        return

    if result:
        msg = f"{result['name']} 当前人数: {result['cardCount']} 人"
        for ann in result.get("announcements", []):
            content = _announcement_content(ann)
            if content:
                msg += f"\n{content}"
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

    try:
        result = await maij_api.get_place(place_name, "common")
    except MaiJAPIError as exc:
        log.debug(
            f"机厅查询未成功，静默忽略: "
            f"place={place_name} code={exc.code} status={exc.status}"
        )
        return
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
            {
                "content": content,
                "expire_time": str(ann.get("expireTime") or "")[:10],
            }
            for ann in result.get("announcements", [])
            if isinstance(ann, dict)
            if (content := _announcement_content(ann))
        ],
        "botname": get_botname(),
    }

    try:
        img_path = await renderer.render_html(render_template("arcade.html", data), width=500)
        yield event.image_result(img_path)
        asyncio.create_task(delayed_cleanup(img_path))
    except Exception as exc:
        logger.error(f"生成机厅详情图失败: {exc}")
        yield event.plain_result(
            f"{data['place_name']} 当前人数: {data['total_count']} 人\n"
            f"更新时间: {data['update_time']}"
        )


async def city_ranking_handler(event: AstrMessageEvent):
    if not re.match(r"^(机厅几人|机厅列表|jtj|jtlb)$", event.message_str.strip()):
        yield event.plain_result("格式：机厅几人 / jtj / 机厅列表")
        return

    try:
        result = await maij_api.get_city_card()
    except MaiJAPIError as exc:
        yield event.plain_result(exc.user_message())
        return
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
    places_data = []
    for place, parsed_time in zip(updated, times):
        card_count = int(place.get("cardCount", 0))
        places_data.append(
            {
                "name": place.get("name", "未知机厅"),
                "cardCount": card_count,
                "update_time_short": parsed_time.strftime("%m-%d %H:%M"),
                "time_color": get_time_color(
                    parsed_time.isoformat(),
                    min_time,
                    max_time,
                ),
                "count_class": get_count_class(card_count),
            }
        )
    places_data.sort(key=lambda x: x["cardCount"])

    html = render_template(
        "ranking.html",
        {
            "places": places_data,
            "total_count": sum(place["cardCount"] for place in places_data),
            "palette_basis": "crowd",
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
    try:
        result = await maij_api.get_city_card()
    except MaiJAPIError as exc:
        yield event.plain_result(exc.user_message())
        return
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

    match = re.match(r"^写公告\s+(.+?)\s+(.+)$", _message_text(event))
    if not match:
        yield event.plain_result("格式错误。示例：写公告 大唐 1p坏了，只能单刷")
        return

    place_name = match.group(1).strip()
    content = match.group(2).strip()
    if len(content) > 200:
        yield event.plain_result("公告内容不能超过 200 字")
        return

    try:
        result = await maij_api.add_announcement(
            place_name=place_name,
            uploader_id=int(event.get_sender_id()),
            uploader_group_id=int(group_id),
            content=content,
        )
    except MaiJAPIError as exc:
        yield event.plain_result(exc.user_message())
        return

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

    match = re.match(r"^续期\s+(.+?)\s+(\d+)$", _message_text(event))
    if not match:
        yield event.plain_result("格式错误，示例：续期 泛时空 114514")
        return

    try:
        result = await maij_api.renew_announcement(
            match.group(1).strip(),
            int(match.group(2)),
            int(event.get_sender_id()),
            int(group_id),
        )
    except MaiJAPIError as exc:
        yield event.plain_result(exc.user_message())
        return
    if result:
        content = _announcement_content(result)
        expire_time = str(result.get("expireTime") or "未知")[:10]
        message = "公告已续期一周"
        if content:
            message += f"\n{content}"
        message += f"\n新过期时间: {expire_time}"
        yield event.plain_result(message)
    else:
        yield event.plain_result("续期失败，请检查机厅名和公告 ID")


async def place_stats_handler(event: AstrMessageEvent):
    match = re.match(r"^(?:stat|统计)\s+(.+)$", _message_text(event), re.IGNORECASE)
    if not match:
        yield event.plain_result("格式：统计 机厅名")
        return

    place_name = match.group(1).strip()
    try:
        result = await maij_api.get_place_stats(place_name)
    except MaiJAPIError as exc:
        yield event.plain_result(exc.user_message())
        return
    if not result or not result.get("data"):
        yield event.plain_result(f"暂无『{place_name}』的统计数据")
        return

    view_data = prepare_stats_data(result)
    if not view_data:
        yield event.plain_result(f"暂无『{place_name}』的有效统计数据")
        return
    view_data.update(
        {
            "generated_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "botname": get_botname(),
        }
    )
    try:
        img_path = await renderer.render_html(
            render_template("stats.html", view_data), width=600
        )
        yield event.image_result(img_path)
        asyncio.create_task(delayed_cleanup(img_path))
    except Exception as exc:
        logger.error(f"渲染统计卡片失败: {exc}")
        yield event.plain_result(
            f"{view_data['place_name']}：当前 {view_data['latest']} 人，"
            f"均值 {view_data['average']} 人，峰值 {view_data['maximum']} 人"
        )


async def place_trend_handler(event: AstrMessageEvent):
    match = re.match(r"^(趋势|trend)\s+(.+)$", _message_text(event), re.IGNORECASE)
    if not match:
        yield event.plain_result("格式：趋势 机厅名 或 trend 机厅名")
        return

    place_name = match.group(2).strip()
    try:
        result = await maij_api.get_place_stats(place_name)
    except MaiJAPIError as exc:
        yield event.plain_result(exc.user_message())
        return
    if not result or not result.get("data"):
        yield event.plain_result(f"无法生成『{place_name}』的趋势图")
        return
    view_data = prepare_stats_data(result)
    if not view_data:
        yield event.plain_result(f"暂无『{place_name}』的有效趋势数据")
        return
    view_data.update(
        {
            "generated_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "botname": get_botname(),
        }
    )

    try:
        img_path = await renderer.render_html(
            render_template("trend.html", view_data), width=760
        )
        yield event.image_result(img_path)
        asyncio.create_task(delayed_cleanup(img_path))
    except Exception as e:
        logger.error(f"渲染图表失败: {e}")
        yield event.plain_result("生成图表失败，请稍后再试")
