import asyncio
import cv2
import numpy as np
from browser_manager import BrowserManager
from maps_manager import MapsManager
from corner_detector import CornerDetector
import config
from config import logger

async def test_single_cycle():
    logger.info("=== Starting Validation Test: Single-Row Cycle ===")
    
    # 1. Initialize browser
    browser_mgr = BrowserManager()
    await browser_mgr.start(headless=False)
    
    try:
        # 2. Setup managers
        maps = MapsManager(browser_mgr.page)
        detector = CornerDetector()
        
        # Use coordinates of a building from the KML data
        sample_lat, sample_lon = 12.9531882, 77.7167889
        logger.info(f"Using test coordinates: Lat {sample_lat}, Lon {sample_lon}")
        
        # 3. Geolocate on Google Maps
        await maps.open_coordinates(sample_lat, sample_lon, zoom=20)
        await asyncio.sleep(4)  # Wait for satellite details to render
        
        # 4. Capture screenshot
        screenshot_path = config.BASE_DIR / "test_screenshot.png"
        await maps.capture_footprint(str(screenshot_path))
        
        # 5. Detect Corners
        logger.info("Processing captured footprint image for corner detection...")
        corners = detector.detect_corners(str(screenshot_path))
        logger.info(f"Successfully detected corners: {corners}")
        
        # 6. Save visual output (drawing corners on the image for validation)
        img = cv2.imread(str(screenshot_path))
        if img is not None:
            # Draw lines and corner numbers
            for idx, pt in enumerate(corners):
                cv2.circle(img, pt, 8, (0, 0, 255), -1)
                cv2.putText(img, str(idx+1), (pt[0]+10, pt[1]-10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            output_visual = config.BASE_DIR / "test_output.png"
            cv2.imwrite(str(output_visual), img)
            logger.info(f"Visual validation image saved to: {output_visual}")
            
    except Exception as e:
        logger.error(f"Error during validation test: {e}")
        await browser_mgr.capture_failure("validation_test_error")
    finally:
        await browser_mgr.close()
        logger.info("=== Validation Test Finished ===")

if __name__ == "__main__":
    asyncio.run(test_single_cycle())
