import json
import asyncio
from browser_manager import BrowserManager
from canvas_parser import CanvasParser
from containment_checker import is_point_inside_polygon
from maps_manager import MapsManager
from corner_detector import CornerDetector
import config
from config import logger

class AnnotationAgent:
    def __init__(self):
        self.browser_mgr = BrowserManager()
        self.detector = CornerDetector()
        self.state = self._load_state()

    def _load_state(self) -> dict:
        """Loads state progress from state file."""
        if config.STATE_FILE.exists():
            try:
                with open(config.STATE_FILE, "r") as f:
                    logger.info("Loading progress from saved state...")
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load state: {e}")
        return {"current_index": 0, "processed_count": 0}

    def _save_state(self):
        """Saves current progress state."""
        try:
            with open(config.STATE_FILE, "w") as f:
                json.dump(self.state, f)
            logger.info(f"Progress state saved: {self.state}")
        except Exception as e:
            logger.error(f"Failed to save state: {e}")

    async def run(self, max_items: int = 10):
        """Main loop that runs the automated annotation process using two browser tabs."""
        logger.info("Initializing annotation agent...")
        await self.browser_mgr.start(headless=False)
        
        try:
            # Login if necessary
            await self.browser_mgr.login()
            
            # The first tab is the Annotation Tab
            annotation_page = self.browser_mgr.page
            
            # Open a second tab for Google Maps
            context = annotation_page.context
            maps_page = await context.new_page()
            
            parser = CanvasParser(annotation_page)
            maps = MapsManager(maps_page)
            
            # Start queue loop
            while self.state["processed_count"] < max_items:
                logger.info(f"--- Processing item #{self.state['processed_count'] + 1} (Index: {self.state['current_index']}) ---")
                
                # Switch to Annotation Tab
                await annotation_page.bring_to_front()
                
                # Step 1: Wait for canvas load
                canvas_loaded = await parser.wait_for_canvas_load()
                if not canvas_loaded:
                    logger.warning("Canvas failed to load. Reloading page and retrying...")
                    await annotation_page.reload()
                    await asyncio.sleep(5)
                    continue

                # Step 1 & 2: Extract displayed polygon and calculate centroid
                polygon_coords = await parser.extract_polygon()
                if not polygon_coords:
                    logger.warning("No polygon coordinates found. Skipping item.")
                    self.state["current_index"] += 1
                    self._save_state()
                    continue

                xs = [pt[0] for pt in polygon_coords]
                ys = [pt[1] for pt in polygon_coords]
                centroid_lat = sum(xs) / len(xs)
                centroid_lon = sum(ys) / len(ys)
                
                logger.info(f"Polygon Centroid: ({centroid_lat}, {centroid_lon})")

                screenshot_path = config.SCREENSHOTS_DIR / f"footprint_{self.state['current_index']}.png"
                
                # Step 3 & 4: Switch to Maps Tab, open coordinates, and screenshot
                await maps_page.bring_to_front()
                try:
                    await maps.open_satellite_view(centroid_lat, centroid_lon, zoom=21)
                    await maps.capture_footprint(str(screenshot_path))
                except Exception as e:
                    logger.error(f"Error during Maps geolocation stage: {e}")
                    await self.browser_mgr.capture_failure("maps_stage_error")
                    # Move to next item in annotation tool
                    await annotation_page.bring_to_front()
                    await self._click_next_button(annotation_page)
                    continue

                # Step 5 & 6: Corner Detection (OpenCV approximate polygon -> 4 corners)
                corners = self.detector.detect_corners(str(screenshot_path))
                logger.info(f"Detected 4 extreme corners: {corners}")

                # Step 7: Return to Annotation page
                logger.info("Returning to annotation page tab...")
                await annotation_page.bring_to_front()

                # Step 8: Playwright clicks each corner
                success = await self._submit_annotations(annotation_page, corners)
                
                if success:
                    logger.info("Annotation successfully validated and submitted.")
                    self.state["processed_count"] += 1
                else:
                    logger.warning("Annotation validation failed or timed out.")

                self.state["current_index"] += 1
                self._save_state()
                
                # Step 9: Continue next item
                await self._click_next_button(annotation_page)
                await asyncio.sleep(2)

        except Exception as e:
            logger.error(f"Critical exception in agent execution loop: {e}")
            await self.browser_mgr.capture_failure("critical_loop_crash")
        finally:
            await self.browser_mgr.close()
            logger.info("Annotation agent execution finished.")

    async def _click_next_button(self, page: Page):
        """Helper to navigate to next image/item in queue."""
        try:
            next_btn = await page.locator("button[id*='next'], button[class*='next'], button:has-text('Next')").first
            if await next_btn.is_visible():
                await next_btn.click()
                await page.wait_for_load_state("networkidle")
        except Exception as e:
            logger.debug(f"Could not find or click next button: {e}")

    async def _submit_annotations(self, page: Page, corners: list) -> bool:
        """Inputs the 4 corner coordinates and triggers submit/validation."""
        try:
            logger.info("Playwright clicking 4 extreme corners on canvas...")
            
            canvas = await page.wait_for_selector("canvas", timeout=5000)
            box = await canvas.bounding_box()
            if box:
                # Click the 4 corners physically on the canvas
                for pt in corners:
                    # Depending on how CornerDetector returns points:
                    # If points are relative to the screenshot (e.g. 800x600), we map them to the canvas box size.
                    # Assuming corners are absolute (x, y) relative to top-left of the screenshot/canvas.
                    # This is a mock click sequence! 
                    click_x = box["x"] + pt[0]
                    click_y = box["y"] + pt[1]
                    await page.mouse.click(click_x, click_y)
                    await asyncio.sleep(0.3)
            
            # Click submit/validate button
            submit_btn = await page.locator("button[type='submit'], button:has-text('Validate'), button:has-text('Submit')").first
            if await submit_btn.is_visible():
                await submit_btn.click()
                await page.wait_for_load_state("networkidle")
                return True
                
        except Exception as e:
            logger.error(f"Failed to submit coordinates: {e}")
            
        return False
