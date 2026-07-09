import asyncio
from browser_manager import BrowserManager
import config
from config import logger

async def fetch_polygon_coords():
    logger.info("=== Opening Direct URL for polygon_02043 ===")
    
    browser_mgr = BrowserManager()
    await browser_mgr.start(headless=False)
    
    try:
        # Generate the direct centered URL at zoom level 20 for polygon_02043 centroid
        target_url = "https://www.google.com/maps/d/u/0/edit?mid=1rVfOQCFC3gWskPqP6MwFq3r8obvq-3c&ll=12.9557855,77.7130310&z=20"
        logger.info(f"Opening target URL: {target_url}")
        await browser_mgr.page.goto(target_url, timeout=config.TIMEOUT_PAGE_LOAD)
        
        # Wait for map canvas to load
        await browser_mgr.page.wait_for_selector(".map-canvas, canvas", state="visible", timeout=15000)
        logger.info("Map loaded successfully.")
        
        # Keep browser open and stop there
        logger.info("Stopping execution as requested. Browser remains open...")
        while True:
            await asyncio.sleep(1)
            
    except Exception as e:
        logger.error(f"Error: {e}")
        await browser_mgr.close()

if __name__ == "__main__":
    asyncio.run(fetch_polygon_coords())
