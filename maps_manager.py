import asyncio
from playwright.async_api import Page
import config
from config import logger

class MapsManager:
    def __init__(self, page: Page):
        self.page = page

    async def open_satellite_view(self, lat: float, lon: float, zoom: int = 21):
        """
        Opens the standard Google Maps URL directly to the satellite view at max zoom
        for a given coordinate, without searching.
        """
        # /data=!3m1!1e3 forces satellite imagery without labels.
        url = f"https://www.google.com/maps/@{lat},{lon},{zoom}z/data=!3m1!1e3"
        logger.info(f"Opening Google Maps Satellite View: {url}")
        
        try:
            await self.page.goto(url, timeout=config.TIMEOUT_PAGE_LOAD)
            logger.info("Waiting for satellite imagery to settle...")
            # Wait for the canvas area to load
            await self.page.wait_for_selector('canvas', state='visible', timeout=15000)
            await asyncio.sleep(4)  # Wait for satellite tiles to fully stream in
        except Exception as e:
            logger.error(f"Failed to load satellite view: {e}")
            raise
            
    async def open_coordinates(self, lat: float, lon: float, zoom: int = 21):
        """
        Opens the Google My Maps URL, searches for coordinates in the search box,
        and zooms/scales the map until the scale is exactly '5 m'.
        """
        my_maps_url = "https://www.google.com/maps/d/u/0/edit?mid=1rVfOQCFC3gWskPqP6MwFq3r8obvq-3c"
        logger.info(f"Opening Google My Maps: {my_maps_url}")
        
        try:
            # Open My Maps page
            await self.page.goto(my_maps_url, timeout=config.TIMEOUT_PAGE_LOAD)
            
            # Search box selectors
            search_box_selector = 'input#mapsprosearch-field, input.tk3N6e-y4JFTd'
            
            # Check if search box is immediately available, or if we need to wait for user login
            try:
                logger.info("Checking if My Maps is already loaded...")
                await self.page.wait_for_selector(search_box_selector, state="visible", timeout=5000)
                logger.info("My Maps search field is ready.")
            except Exception:
                logger.info("=== ACTION REQUIRED ===")
                logger.info("My Maps search field not found. You might need to sign in to your Google Account.")
                logger.info("Please enter your email/password in the opened browser window and complete the login.")
                
                # Interactive pause to allow user to complete login in the browser window
                input("\n👉 Press Enter here in the terminal once you have completed the Google Login and the Map is fully visible...\n")
                
                # Wait for search box again
                logger.info("Resuming execution. Checking for search field...")
                await self.page.wait_for_selector(search_box_selector, state="visible", timeout=config.TIMEOUT_ELEMENT)
            
            # Type coordinates into search box
            coords_query = f"{lat}, {lon}"
            logger.info(f"Entering coordinates: {coords_query}")
            await self.page.fill(search_box_selector, coords_query)
            
            # Press enter to trigger search
            await self.page.press(search_box_selector, "Enter")
            
            # Wait for search marker to load and map to update
            logger.info("Waiting for search query loading and map rendering...")
            await asyncio.sleep(4)
            
            # Zoom to 5m scale
            await self.adjust_zoom_to_5m()
            
        except Exception as e:
            logger.error(f"Failed to load/search on My Maps: {e}")
            raise

    async def get_scale_text(self) -> str:
        """Retrieves the scale text from Google My Maps UI (e.g. '5 m', '10 m')."""
        try:
            selectors = [
                ".map-scale-line", 
                ".scale-text", 
                ".scale-line",
                "[class*='scale-text']",
                "[class*='map-scale']"
            ]
            for sel in selectors:
                elements = await self.page.query_selector_all(sel)
                for el in elements:
                    text = await el.text_content()
                    if text and any(unit in text for unit in ['m', 'ft', 'ft.', 'meters']):
                        return text.strip()
            
            all_text_elements = await self.page.query_selector_all("div, span")
            for el in all_text_elements:
                text = await el.text_content()
                if text:
                    t = text.strip()
                    if t in ['5 m', '10 m', '20 m', '50 m', '100 m', '2 m', '5m', '10m', '20m', '50m']:
                        return t
        except Exception as e:
            logger.debug(f"Error fetching scale text: {e}")
        return ""

    async def adjust_zoom_to_5m(self):
        """Self-correcting zoom algorithm that scrolls mouse wheel until scale is exactly '5 m'."""
        logger.info("Adjusting zoom level until map scale is exactly '5 m'...")
        
        viewport = self.page.viewport_size
        cx = (viewport['width'] // 2) if viewport else 400
        cy = (viewport['height'] // 2) if viewport else 300
        
        await self.page.mouse.move(cx, cy)
        
        max_attempts = 15
        
        for attempt in range(max_attempts):
            scale_text = await self.get_scale_text()
            logger.info(f"Current Map Scale: '{scale_text}' (Attempt {attempt+1}/{max_attempts})")
            
            if "5 m" in scale_text or "5m" in scale_text:
                logger.info("Target scale '5 m' reached successfully!")
                return
                
            zoom_in = True
            if scale_text:
                try:
                    val = float(scale_text.split()[0].replace(',', ''))
                    if 'ft' in scale_text:
                        if val <= 10:
                            zoom_in = False
                    else:  # meters
                        if val < 5:
                            zoom_in = False
                except:
                    pass
            
            delta_y = 120 if zoom_in else -120
            logger.info(f"Zooming {'IN' if zoom_in else 'OUT'} (delta_y={delta_y})...")
            await self.page.mouse.wheel(0, delta_y)
            await asyncio.sleep(1.5)
            
            new_scale = await self.get_scale_text()
            if new_scale == scale_text and new_scale != "":
                logger.info("Scale did not change. Inverting scroll direction...")
                await self.page.mouse.wheel(0, -delta_y)
                await asyncio.sleep(1.5)

        logger.warning("Could not reach exact '5 m' scale within max attempts. Proceeding with best zoom level.")

    async def capture_footprint(self, output_path: str) -> bool:
        """Captures a screenshot of the reference map."""
        try:
            logger.info(f"Capturing screenshot of the polygon to {output_path}...")
            await self.page.screenshot(path=output_path)
            logger.info("Screenshot captured successfully.")
            return True
        except Exception as e:
            logger.error(f"Failed to capture screenshot: {e}")
            return False
