# libraries/maimaidx_subway.py
import json
from pathlib import Path
from typing import Dict, Optional

from astrbot.api import logger


class SubwayData:
    def __init__(self):
        self.lines: Dict[str, dict] = {}
        self._load_all()

    def _load_all(self):
        subway_dir = Path(__file__).parent.parent / "static" / "subway"
        if not subway_dir.exists():
            logger.warning(f"地铁数据目录不存在: {subway_dir}")
            return

        for file in subway_dir.glob("line*.json"):
            try:
                with open(file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                line_name = data.get("line_name")
                if line_name:
                    self.lines[line_name] = data
                    logger.info(f"加载地铁线路: {line_name}")
            except Exception as e:
                logger.error(f"加载地铁数据失败 {file}: {e}")

    def get_line(self, line_name: str) -> Optional[dict]:
        if "号线" not in line_name:
            line_name = f"{line_name}号线"
        return self.lines.get(line_name)

    def get_line_color(self, line_name: str) -> str:
        colors = {
            "1号线": "#EC4147",
            "2号线": "#4072EF",
            "3号线": "#268729",
            "4号线": "#FC9828",
            "5号线": "#B0D351",
            "6号线": "#C99FCD",
            "7号线": "#EAED26",
            "8号线": "#00A9A9",
        }
        return colors.get(line_name, "#888888")


subway = SubwayData()
