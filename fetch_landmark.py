import asyncio
import sys
from browser_manager import BrowserManager
import config
from config import logger

# Target point
TARGET_LAT = 12.9558887
TARGET_LON = 77.71847

async def fetch_landmark():
    logger.info("=== Starting Google Maps Deep Zoom Landmark Extraction ===")
    
    browser_mgr = BrowserManager()
    await browser_mgr.start(headless=False)
    
    try:
        # 1. Open Google Maps
        logger.info("Opening Google Maps...")
        await browser_mgr.page.goto("https://www.google.com/maps", timeout=config.TIMEOUT_PAGE_LOAD)
        
        # 2. Enter coordinates in search box
        search_input_selector = "input[name='q'], .UGojuc"
        await browser_mgr.page.wait_for_selector(search_input_selector, state="visible", timeout=15000)
        
        coords_str = f"{TARGET_LAT}, {TARGET_LON}"
        logger.info(f"Searching for coordinate: {coords_str}")
        await browser_mgr.page.fill(search_input_selector, coords_str)
        await browser_mgr.page.press(search_input_selector, "Enter")
        await asyncio.sleep(6)
        
        # 3. Zoom fully deep using [aria-label="Zoom in"] button
        zoom_in_selector = "button[aria-label='Zoom in']"
        await browser_mgr.page.wait_for_selector(zoom_in_selector, timeout=10000)
        
        click_count = 0
        while True:
            zoom_in_btn = browser_mgr.page.locator(zoom_in_selector).first
            
            # Check if button is disabled (checking disabled attribute or disabled class/aria-disabled)
            is_disabled = await zoom_in_btn.get_attribute("disabled")
            aria_disabled = await zoom_in_btn.get_attribute("aria-disabled")
            
            if is_disabled is not None or aria_disabled == "true":
                logger.info("Zoom in button is now disabled (fully zoomed in deep).")
                break
                
            click_count += 1
            logger.info(f"Zooming in deep: Click {click_count}...")
            await zoom_in_btn.click()
            await asyncio.sleep(1.2)
            
            # Safety limit
            if click_count >= 15:
                logger.warning("Reached safety limit of 15 zoom clicks.")
                break
                
        # 4. Wait for rendering to complete
        logger.info("Pausing 5 seconds for visual rendering...")
        await asyncio.sleep(5)
        
        # 5. Capture final screenshot
        ss_path = config.BASE_DIR / "gmap_landmark_test.png"
        await browser_mgr.page.screenshot(path=str(ss_path))
        logger.info(f"Maximized deep zoom screenshot saved to: {ss_path}")
        
        # 6. Extract nearest landmark names visible in the panel or DOM
        try:
            headings = await browser_mgr.page.locator("h1, h2, .DUwDvf, .fontHeadlineLarge").all_inner_texts()
            logger.info(f"Visible card titles: {headings}")
        except Exception as e:
            logger.warning(f"Could not extract card headings: {e}")
            
        # Keep browser open and stop there
        logger.info("Stopping execution. Browser remains open...")
        while True:
            await asyncio.sleep(1)
            
    except Exception as e:
        logger.error(f"Error: {e}")
        await browser_mgr.close()

if __name__ == "__main__":
    asyncio.run(fetch_landmark())
