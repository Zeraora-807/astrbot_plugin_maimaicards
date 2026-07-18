import asyncio
import tempfile
from playwright.async_api import async_playwright
from astrbot.api import logger


class PlaywrightRenderer:
    """Playwright HTML 渲染器"""
    
    def __init__(self):
        self._browser = None
        self._playwright = None
        self._lock = asyncio.Lock()
    
    async def _ensure_browser(self):
        """确保浏览器实例存在"""
        if self._browser is None:
            async with self._lock:
                if self._browser is None:
                    try:
                        self._playwright = await async_playwright().start()
                        self._browser = await self._playwright.chromium.launch(
                            headless=True,
                            args=['--no-sandbox', '--disable-setuid-sandbox']
                        )
                        logger.info("Playwright 浏览器启动成功")
                    except Exception as e:
                        logger.error(f"启动浏览器失败: {e}")
                        raise
    
    async def render_html(self, html: str, width: int = 1200) -> str:
        """
        渲染 HTML 并返回临时图片路径
        
        Args:
            html: HTML 内容
            width: 视口宽度
        
        Returns:
            临时图片文件路径
        """
        await self._ensure_browser()
        
        context = await self._browser.new_context(
            viewport={"width": width, "height": 1},
            device_scale_factor=2
        )
        page = await context.new_page()
        tmp_path = None
        
        try:
            await page.set_content(html, wait_until="networkidle")
            
            # 获取实际高度
            dimensions = await page.evaluate('''() => {
                const body = document.body;
                const html = document.documentElement;
                return {
                    height: Math.max(
                        body.scrollHeight, body.offsetHeight,
                        html.clientHeight, html.scrollHeight, html.offsetHeight
                    )
                };
            }''')
            
            await page.set_viewport_size({"width": width, "height": dimensions['height']})
            
            # 保存截图
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
            
            await page.screenshot(path=tmp_path, full_page=True)
            return tmp_path
            
        except Exception as e:
            logger.error(f"渲染 HTML 失败: {e}")
            # 清理临时文件
            if tmp_path:
                import os
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            raise
        finally:
            await page.close()
            await context.close()
    
    async def cleanup(self):
        """清理浏览器资源"""
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        self._browser = None
        self._playwright = None
        logger.info("Playwright 资源已释放")


# 全局实例
renderer = PlaywrightRenderer()
