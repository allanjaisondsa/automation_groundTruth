import asyncio
import openpyxl
from shapely.geometry import Point
from browser_manager import BrowserManager
from maps_manager import MapsManager
from corner_detector import CornerDetector
from canvas_parser import CanvasParser
import config
from config import logger

async def run_excel_integration(start_row: int = 2, end_row: int = 250):
    excel_path = "/Users/allanjaisondsa/Downloads/annotation_automation/Data Annotation _ Polygon (2).xlsx"
    
    logger.info("Initializing Excel to Playwright Agent Integration...")
    
    # 1. Load Excel
    try:
        wb = openpyxl.load_workbook(excel_path)
        sheet = wb['GTA | chandivali']
    except Exception as e:
        logger.error(f"Failed to load Excel file: {e}")
        return

    # 2. Init Browser and Logic
    browser_mgr = BrowserManager()
    detector = CornerDetector()
    await browser_mgr.start(headless=False)
    
    try:
        await browser_mgr.login()
        
        # Single-tab setup
        annotation_page = browser_mgr.page
        maps = MapsManager(annotation_page)
        
        # Navigate annotation page to base URL
        await annotation_page.goto(config.ANNOTATION_URL)
        
        # Ensure screenshot directory exists
        config.SCREENSHOTS_DIR.mkdir(exist_ok=True)
        
        # 3. Iterate through Excel
        for row in range(start_row, end_row + 1):
            poly_id = sheet.cell(row=row, column=1).value
            coord_val = sheet.cell(row=row, column=2).value
            status = sheet.cell(row=row, column=4).value  # Column D for status
            
            if not poly_id or not coord_val:
                continue
                
            if status == "Annotated":
                logger.info(f"Row {row} [{poly_id}] already annotated. Skipping.")
                continue
                
            logger.info(f"\n=== Processing Row {row} [{poly_id}] ===")
            
            try:
                parts = coord_val.split(",")
                lat = float(parts[0].strip())
                lon = float(parts[1].strip())
            except Exception as e:
                logger.error(f"Row {row} [{poly_id}]: Error parsing coordinates '{coord_val}': {e}")
                continue
            
            screenshot_path = config.SCREENSHOTS_DIR / f"footprint_{poly_id}.png"
            
            # --- ANNOTATION STAGE ---
            await annotation_page.bring_to_front()
            
            # Search the coordinate on the annotation map (Google My Maps) so it pans to the correct location
            try:
                logger.info(f"Row {row} [{poly_id}]: Searching coordinate {lat}, {lon} on annotation map...")
                search_box_selector = "input#mapsprosearch-field, input.tk3N6e-y4JFTd, input[placeholder='Search']"
                await annotation_page.wait_for_selector(search_box_selector, timeout=5000)
                
                # Clear and fill the search box
                await annotation_page.fill(search_box_selector, f"{lat}, {lon}")
                await annotation_page.press(search_box_selector, "Enter")
                
                # Wait for the map to pan and settle
                await asyncio.sleep(4)
                
                # Zoom in to 5m scale to get a close-up of the building footprint
                await maps.adjust_zoom_to_5m()
                await asyncio.sleep(2)
            except Exception as e:
                logger.error(f"Row {row} [{poly_id}]: Failed to search/zoom on annotation map: {e}")
                
            # --- CAPTURE & DETECT CORNERS ---
            try:
                await maps.capture_footprint(str(screenshot_path))
            except Exception as e:
                logger.error(f"Row {row} [{poly_id}]: Maps capture failed: {e}")
                continue
                
            corners = detector.detect_corners(str(screenshot_path))
            logger.info(f"Row {row} [{poly_id}]: Detected 4 corners: {corners}")
            
            if not corners or len(corners) < 4:
                logger.warning(f"Row {row} [{poly_id}]: Failed to detect 4 valid corners. Skipping.")
                sheet.cell(row=row, column=4).value = "Failed Detection"
                wb.save(excel_path)
                continue
            
            # Wait for canvas on annotation platform
            try:
                canvas = await annotation_page.wait_for_selector("canvas", timeout=10000)
                box = await canvas.bounding_box()
            except Exception as e:
                logger.error(f"Row {row} [{poly_id}]: Canvas not found on annotation page: {e}")
                continue
                
            if box:
                logger.info(f"Row {row} [{poly_id}]: Clicking 4 corners on canvas...")
                for pt in corners:
                    # Map local screenshot relative pixel points to canvas relative points
                    click_x = box["x"] + pt[0]
                    click_y = box["y"] + pt[1]
                    await annotation_page.mouse.click(click_x, click_y)
                    await asyncio.sleep(0.3)
                    
            # Submit / Validate
            try:
                submit_btn = await annotation_page.locator("button[type='submit'], button:has-text('Validate'), button:has-text('Submit')").first
                if await submit_btn.is_visible():
                    await submit_btn.click()
                    await asyncio.sleep(1)
            except Exception as e:
                logger.debug(f"Submit button error: {e}")
                
            # Next Polygon on Web Platform
            try:
                next_btn = await annotation_page.locator("button[id*='next'], button[class*='next'], button:has-text('Next')").first
                if await next_btn.is_visible():
                    await next_btn.click()
                    await asyncio.sleep(1)
            except Exception as e:
                logger.debug(f"Next button error: {e}")
                
            # --- SAVE PROGRESS ---
            sheet.cell(row=row, column=4).value = "Annotated"
            wb.save(excel_path)
            logger.info(f"Row {row} [{poly_id}] Successfully Annotated.")
            
    except Exception as e:
        logger.critical(f"Critical execution error: {e}")
    finally:
        await browser_mgr.close()
        logger.info("Service completed.")

if __name__ == "__main__":
    asyncio.run(run_excel_integration(start_row=2, end_row=250))
