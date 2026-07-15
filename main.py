from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

from . import log
from .libraries.maimaidx_maij_api import maij_api


@register("astrbot_plugin_maimaidx", "Genarch", "maimaiDX 插件(查卡)", "1.0.0")
class MaimaiDXPlugin(Star):
    def __init__(self, context: Context, config: dict = None):
        super().__init__(context)
        self.config = config or {}

        bot_name = self.config.get("bot_name", "Bot")
        import sys

        pkg_name = __name__.rsplit(".", 1)[0]
        if pkg_name in sys.modules:
            module = sys.modules[pkg_name]
            setattr(module, "_BOTNAME", bot_name)
            log.info(f"已设置 bot 名称: {bot_name}")

        bot_config = context.get_config()
        admins = bot_config.get("admins_id", [])
        self.superusers = [str(admin) for admin in admins] if admins else []
        if self.superusers:
            log.info(f"从 AstrBot 配置中获取到管理员 ID 列表: {self.superusers}")
        else:
            log.warning("未找到管理员 ID，部分需要管理员权限的命令可能不可用")

    async def initialize(self):
        maij_token = self.config.get("maij_token", "")
        if maij_token:
            maij_api.set_token(maij_token)
            log.info("查卡器 API token 已设置")
        else:
            log.warning("未配置查卡器 API token")
        log.info("maimaiDX 插件（查卡）初始化完成")

    @filter.regex(r"^(?P<place>[^\s]+)(((?P<expr>[+＋=＝\-－]\s?\d+)\s?卡?)|(?P<special>\+\+|--)\s?)$")
    async def arcade_person(self, event: AstrMessageEvent):
        from .command.mai_arcade import arcade_person_handler

        async for result in arcade_person_handler(event):
            yield result

    @filter.regex(r"^(?P<place>[^\s]+)\s?(?P<count>\d+)\s?卡?$")
    async def arcade_person_implicit(self, event: AstrMessageEvent):
        from .command.mai_arcade import arcade_person_implicit_handler

        async for result in arcade_person_implicit_handler(event):
            yield result

    @filter.regex(r"^([^\s]+)(几人|几卡|j)$|^查询\s+([^\s]+)$")
    async def arcade_query(self, event: AstrMessageEvent):
        from .command.mai_arcade import arcade_query_handler

        async for result in arcade_query_handler(event):
            yield result

    @filter.regex(r"^(机厅几人|机厅列表|jtj|jtlb)$")
    async def city_ranking(self, event: AstrMessageEvent):
        from .command.mai_arcade import city_ranking_handler

        async for result in city_ranking_handler(event):
            yield result

    @filter.command("看公告")
    async def city_announcements(self, event: AstrMessageEvent):
        from .command.mai_arcade import city_announcements_handler

        async for result in city_announcements_handler(event):
            yield result

    @filter.command("写公告")
    async def add_announcement(self, event: AstrMessageEvent):
        from .command.mai_arcade import add_announcement_handler

        async for result in add_announcement_handler(event):
            yield result

    @filter.command("续期")
    async def renew_announcement(self, event: AstrMessageEvent):
        from .command.mai_arcade import renew_announcement_handler

        async for result in renew_announcement_handler(event):
            yield result

    @filter.command("stat")
    async def place_stats(self, event: AstrMessageEvent):
        from .command.mai_arcade import place_stats_handler

        async for result in place_stats_handler(event):
            yield result

    @filter.regex(r"^/?(趋势|trend)\s+(.+)$")
    async def place_trend(self, event: AstrMessageEvent):
        from .command.mai_arcade import place_trend_handler

        async for result in place_trend_handler(event):
            yield result

    @filter.regex(r"^地铁\s+(.+)$")
    async def subway_line(self, event: AstrMessageEvent):
        from .command.mai_subway import subway_line_handler

        async for result in subway_line_handler(event):
            yield result
