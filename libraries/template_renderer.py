# libraries/template_renderer.py
from pathlib import Path
from jinja2 import Environment, FileSystemLoader

# 获取模板目录路径
TEMPLATE_DIR = Path(__file__).parent.parent / "templates"

# 创建 Jinja2 环境
env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    autoescape=True
)

def render_template(template_name: str, data: dict = None) -> str:
    """
    渲染 HTML 模板
    
    Args:
        template_name: 模板文件名，如 "ranking.html"
        data: 模板变量字典
    
    Returns:
        渲染后的 HTML 字符串
    """
    if data is None:
        data = {}
    
    template = env.get_template(template_name)
    return template.render(**data)