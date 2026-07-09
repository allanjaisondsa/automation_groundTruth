import asyncio
from browser_manager import BrowserManager
from maps_manager import MapsManager
import config
from config import logger

TARGET_LAT = 12.954284
TARGET_LON = 77.7064868

async def run_zoom_max():
    browser_mgr = BrowserManager()
    await browser_mgr.start(headless=False)
    
    try:
        my_maps_url = "https://www.google.com/maps/d/u/0/edit?mid=1rVfOQCFC3gWskPqP6MwFq3r8obvq-3c"
        logger.info(f"Opening Google My Maps: {my_maps_url}")
        await browser_mgr.page.goto(my_maps_url, timeout=config.TIMEOUT_PAGE_LOAD)
        
        search_box_selector = 'input#mapsprosearch-field, input.tk3N6e-y4JFTd'
        await browser_mgr.page.wait_for_selector(search_box_selector, state="visible", timeout=15000)
            
        # Search coordinates
        coords_query = f"{TARGET_LAT}, {TARGET_LON}"
        logger.info(f"Searching coordinates: {coords_query}")
        await browser_mgr.page.fill(search_box_selector, coords_query)
        await browser_mgr.page.press(search_box_selector, "Enter")
        await asyncio.sleep(3)
        
        # Click on the search result in the sidebar to center the map on the pin
        logger.info("Clicking on the search result in the sidebar...")
        # We look for a list item or text matching the coordinates in the sidebar panel
        result_selector = f"text={coords_query}"
        await browser_mgr.page.click(result_selector)
        await asyncio.sleep(4)
        
        # Zoom in completely (scroll wheel zoom in multiple times)
        logger.info("Zooming in completely (scrolling to maximum)...")
        viewport = browser_mgr.page.viewport_size
        cx = (viewport['width'] // 2) if viewport else 400
        cy = (viewport['height'] // 2) if viewport else 300
        await browser_mgr.page.mouse.move(cx, cy)
        
        # Scroll up 15 times to zoom in fully
        for i in range(15):
            await browser_mgr.page.mouse.wheel(0, -120)  # Scroll up to zoom in
            await asyncio.sleep(0.3)
            
        await asyncio.sleep(3) # Let details render
        
        # Capture screenshot
        output_path = config.BASE_DIR / "my_maps_scrolled.png"
        await browser_mgr.page.screenshot(path=str(output_path))
        logger.info(f"Max-zoom screenshot captured and saved to: {output_path}")
        
    except Exception as e:
        logger.error(f"Error: {e}")
    finally:
        await browser_mgr.close()

if __name__ == "__main__":
    asyncio.run(run_zoom_max())
