import asyncio
import urllib.request
import json
from playwright.async_api import async_playwright
import config
from config import logger

class BrowserManager:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.user_data_dir = config.BASE_DIR / "user_data"
        self.user_data_dir.mkdir(exist_ok=True)

    async def start(self, headless: bool = False):
        """
        Attempts to connect to an already running browser on remote debugging port 9222 (CDP).
        If not available, falls back to launching a new persistent browser context.
        """
        try:
            self.playwright = await async_playwright().start()
            
            # Check if port 9222 is active (e.g. Brave running with --remote-debugging-port=9222)
            is_cdp_available = False
            try:
                with urllib.request.urlopen("http://localhost:9222/json/version", timeout=2) as response:
                    if response.status == 200:
                        is_cdp_available = True
            except:
                pass
                
            if is_cdp_available:
                logger.info("Detected running browser on remote debugging port 9222. Connecting via CDP...")
                # Connect over CDP
                self.browser = await self.playwright.chromium.connect_over_cdp("http://localhost:9222")
                # Get the first active page or create one
                if self.browser.contexts:
                    self.context = self.browser.contexts[0]
                    if self.context.pages:
                        self.page = self.context.pages[0]
                
                if not self.page:
                    if not self.context:
                        self.context = await self.browser.new_context()
                    self.page = await self.context.new_page()
                    
                logger.info("Connected to Brave/Chrome over CDP successfully.")
            else:
                logger.info("Remote debugging port 9222 not active. Falling back to persistent context...")
                self.context = await self.playwright.chromium.launch_persistent_context(
                    user_data_dir=str(self.user_data_dir),
                    headless=headless
                )
                pages = self.context.pages
                self.page = pages[0] if pages else await self.context.new_page()
                logger.info("Browser launched successfully in persistent context mode.")
                
        except Exception as e:
            logger.error(f"Failed to initialize browser: {e}")
            await self.close()
            raise

    async def login(self):
        """Performs authentication logic on the target site."""
        if not config.USERNAME or not config.PASSWORD:
            logger.info("No credentials provided, skipping login steps.")
            return

        try:
            logger.info(f"Navigating to {config.ANNOTATION_URL} for login check...")
            await self.page.goto(config.ANNOTATION_URL, timeout=config.TIMEOUT_PAGE_LOAD)
            
            logger.info("Checking for login form fields...")
            try:
                username_field = await self.page.wait_for_selector("input[type='email'], input[type='text'], input[name='username']", timeout=10000)
                if username_field:
                    await username_field.fill(config.USERNAME)
                    
                    # Password field often requires hitting 'Next' on Google, but we'll try direct fill first
                    password_field = await self.page.locator("input[type='password']").first
                    if await password_field.is_visible():
                        await password_field.fill(config.PASSWORD)
                    
                    submit_btn = await self.page.locator("button[type='submit'], input[type='submit']").first
                    if await submit_btn.is_visible():
                        await submit_btn.click()
                    
                    await self.page.wait_for_load_state("networkidle")
                    logger.info("Authentication completed successfully.")
            except Exception:
                logger.info("No login form detected, assuming already logged in via persistent context.")
                return
        except Exception as e:
            logger.error(f"Failed to navigate during login phase: {e}")
            await self.capture_failure("login_failure")

    async def capture_failure(self, name_prefix: str = "failure"):
        """Captures a screenshot and saves current page source code for debugging."""
        if self.page:
            try:
                screenshot_path = config.SCREENSHOTS_DIR / f"{name_prefix}_{int(asyncio.get_event_loop().time())}.png"
                await self.page.screenshot(path=str(screenshot_path))
                logger.info(f"Saved failure screenshot to {screenshot_path}")
                
                html_path = config.SCREENSHOTS_DIR / f"{name_prefix}_{int(asyncio.get_event_loop().time())}.html"
                content = await self.page.content()
                with open(html_path, "w", encoding="utf-8") as f:
                    f.write(content)
                logger.info(f"Saved failure HTML source to {html_path}")
            except Exception as e:
                logger.error(f"Could not capture failure logs: {e}")

    async def close(self):
        """Cleanly releases browser and playwright resources."""
        logger.info("Closing browser context...")
        if self.page:
            try:
                await self.page.close()
            except:
                pass
        if self.context:
            try:
                await self.context.close()
            except:
                pass
        if self.browser:
            try:
                await self.browser.close()
            except:
                pass
        if self.playwright:
            try:
                await self.playwright.stop()
            except:
                pass
        logger.info("Browser context closed.")
