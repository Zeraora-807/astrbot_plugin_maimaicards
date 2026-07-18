# libraries/maimaidx_subway.py
import json
from pathlib import Path
from typing import Dict, Optional

from astrbot.api import logger

from .subway_style import STANDARD_LINE_COLORS, normalize_line_name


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
                # line_name 是当前字段；line 兼容早期线路文件。
                line_name = data.get("line_name") or data.get("line")
                if line_name:
                    data.setdefault("line_name", line_name)
                    self.lines[line_name] = data
                    logger.info(f"加载地铁线路: {line_name}")
            except Exception as e:
                logger.error(f"加载地铁数据失败 {file}: {e}")

    def get_line(self, line_name: str) -> Optional[dict]:
        canonical = normalize_line_name(line_name)
        result = self._find_line(canonical)
        if result:
            return result

        # 支持运行期间新增或修改 line*.json，无需等到下次进程启动。
        self._load_all()
        return self._find_line(canonical)

    def _find_line(self, canonical: str) -> Optional[dict]:
        for stored_name, data in self.lines.items():
            if normalize_line_name(stored_name) == canonical:
                return data
        return None

    def get_line_color(self, line_name: str) -> str:
        return STANDARD_LINE_COLORS.get(normalize_line_name(line_name), "#888888")


subway = SubwayData()
