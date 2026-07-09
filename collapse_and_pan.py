import asyncio
import re
from browser_manager import BrowserManager
import config
from config import logger

# Target point
TARGET_LAT = 12.9559998
TARGET_LON = 77.7091642

async def collapse_and_pan():
    logger.info("=== Starting Collapse & Pan Validation Test (160px Offset) ===")
    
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
        
        # 3. Collapse side panel
        collapse_btn_selector = "button.yra0jd, .gYkzb button.yra0jd"
        await browser_mgr.page.wait_for_selector(collapse_btn_selector, timeout=5000)
        await browser_mgr.page.click(collapse_btn_selector)
        await asyncio.sleep(2)
        
        # 4. Drag the map left by exactly 160 pixels to pan it
        pan_val = 160
        map_canvas = browser_mgr.page.locator("canvas").first
        box = await map_canvas.bounding_box()
        if box:
            start_x = box["x"] + box["width"] / 2
            start_y = box["y"] + box["height"] / 2
            end_x = start_x - pan_val
            end_y = start_y
            
            logger.info(f"Dragging map from ({start_x}, {start_y}) to ({end_x}, {end_y}) to pan left by {pan_val}px...")
            await browser_mgr.page.mouse.move(start_x, start_y)
            await browser_mgr.page.mouse.down()
            await browser_mgr.page.mouse.move(end_x, end_y, steps=15)
            await browser_mgr.page.mouse.up()
            await asyncio.sleep(2)
            
        # 5. Zoom in fully deep using [aria-label="Zoom in"] button
        zoom_in_selector = "button[aria-label='Zoom in']"
        await browser_mgr.page.wait_for_selector(zoom_in_selector, timeout=5000)
        
        click_count = 0
        while True:
            zoom_in_btn = browser_mgr.page.locator(zoom_in_selector).first
            is_disabled = await zoom_in_btn.get_attribute("disabled")
            aria_disabled = await zoom_in_btn.get_attribute("aria-disabled")
            
            if is_disabled is not None or aria_disabled == "true":
                logger.info("Zoom in button is disabled (fully zoomed in deep).")
                break
                
            click_count += 1
            logger.info(f"Zooming in deep: Click {click_count}...")
            await zoom_in_btn.click()
            await asyncio.sleep(1.2)
            
            # Safety limit
            if click_count >= 15:
                break
                
        # Pause for 5 seconds for visual confirmation
        logger.info("Pausing for 5 seconds to display final view...")
        await asyncio.sleep(5)
        
        # Take final screenshot and copy to artifacts
        ss_path = config.BASE_DIR / "gmap_landmark_test.png"
        await browser_mgr.page.screenshot(path=str(ss_path))
        logger.info(f"Screenshot saved to: {ss_path}")
        
    except Exception as e:
        logger.error(f"Error during collapse & pan execution: {e}")
    finally:
        await browser_mgr.close()

if __name__ == "__main__":
    asyncio.run(collapse_and_pan())
