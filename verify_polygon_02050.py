import asyncio
import sys
import xml.etree.ElementTree as ET
from shapely.geometry import Polygon, Point
from browser_manager import BrowserManager
from maps_manager import MapsManager
import config
from config import logger

# Test targets
TARGET_LAT = 12.9558887
TARGET_LON = 77.7184700
TARGET_POLY_ID = "polygon_02050"

def get_kml_polygon_geometry(poly_id: str):
    """Extracts polygon geometry from the KML file."""
    kml_path = "/Users/allanjaisondsa/Downloads/Outlet 141 Polygons (Half - Latitude  Rajashree Layout).kml"
    tree = ET.parse(kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    placemarks = root.findall('.//kml:Placemark', ns)
    for pm in placemarks:
        name_el = pm.find('kml:name', ns)
        name = name_el.text.strip() if name_el is not None else ""
        
        if name == poly_id:
            poly_el = pm.find('.//kml:Polygon', ns)
            if poly_el is not None:
                outer_bound = poly_el.find('.//kml:outerBoundaryIs', ns)
                if outer_bound is not None:
                    linear_ring = outer_bound.find('.//kml:LinearRing', ns)
                    if linear_ring is not None:
                        coords_el = linear_ring.find('kml:coordinates', ns)
                        if coords_el is not None and coords_el.text:
                            coords_str = coords_el.text.strip()
                            points = []
                            for pt_str in coords_str.split():
                                parts = pt_str.split(',')
                                if len(parts) >= 2:
                                    lon, lat = float(parts[0]), float(parts[1])
                                    points.append((lon, lat))
                            if len(points) >= 3:
                                return Polygon(points)
    return None

async def verify_containment():
    logger.info("=== Starting Step-by-Step Mixed Validation Test ===")
    
    # Extract polygon from KML and compute its centroid
    poly_geom = get_kml_polygon_geometry(TARGET_POLY_ID)
    if poly_geom is None:
        logger.error(f"FAIL: Polygon '{TARGET_POLY_ID}' not found in KML file.")
        sys.exit(1)
        
    poly_centroid = poly_geom.centroid
    poly_lat = poly_centroid.y
    poly_lon = poly_centroid.x
    
    logger.info(f"Polygon '{TARGET_POLY_ID}' Centroid Coordinates: {poly_lat}, {poly_lon}")
    logger.info(f"Target Coordinate Coordinates: {TARGET_LAT}, {TARGET_LON}")
    
    browser_mgr = BrowserManager()
    await browser_mgr.start(headless=False)
    
    try:
        # 1. First open polygon URL directly and take screenshot
        poly_url = f"https://www.google.com/maps/d/u/0/edit?mid=1rVfOQCFC3gWskPqP6MwFq3r8obvq-3c&ll={poly_lat},{poly_lon}&z=20"
        logger.info(f"1. Opening polygon URL: {poly_url}")
        await browser_mgr.page.goto(poly_url, timeout=config.TIMEOUT_PAGE_LOAD)
        await browser_mgr.page.wait_for_selector(".map-canvas, canvas", state="visible", timeout=15000)
        await asyncio.sleep(4)
        
        polygon_ss_path = config.BASE_DIR / "polygon_ss.png"
        await browser_mgr.page.screenshot(path=str(polygon_ss_path))
        logger.info(f"Polygon screenshot saved to: {polygon_ss_path}")
        
        # 2. Open base map URL, search coordinates, center, and zoom until greyed out
        logger.info("2. Opening base Google My Maps URL to search coordinate...")
        base_url = "https://www.google.com/maps/d/u/0/edit?mid=1rVfOQCFC3gWskPqP6MwFq3r8obvq-3c"
        await browser_mgr.page.goto(base_url, timeout=config.TIMEOUT_PAGE_LOAD)
        
        search_box_selector = 'input#mapsprosearch-field, input.tk3N6e-y4JFTd'
        await browser_mgr.page.wait_for_selector(search_box_selector, state="visible", timeout=15000)
        
        # Search coordinates
        coords_query = f"{TARGET_LAT}, {TARGET_LON}"
        logger.info(f"Searching for coordinates: {coords_query}")
        await browser_mgr.page.fill(search_box_selector, coords_query)
        await browser_mgr.page.press(search_box_selector, "ArrowDown")
        await browser_mgr.page.press(search_box_selector, "Enter")
        await asyncio.sleep(4)
        
        # Click search result list item in sidebar to center map viewport on coordinates pin
        logger.info("Centering map viewport on coordinates by clicking sidebar result...")
        sidebar_result_selector = f"[title='{coords_query}']"
        await browser_mgr.page.wait_for_selector(sidebar_result_selector, timeout=10000)
        await browser_mgr.page.click(sidebar_result_selector)
        await asyncio.sleep(3)
        
        # Dismiss details card popup
        await browser_mgr.page.keyboard.press("Escape")
        await asyncio.sleep(1)
        
        # Expand Map camera controls toolbar to reveal the #zoomInButton
        logger.info("Expanding Map camera controls toolbar...")
        camera_ctrls_selector = "button[title='Map camera controls'], [aria-label='Map camera controls']"
        await browser_mgr.page.wait_for_selector(camera_ctrls_selector, timeout=5000)
        await browser_mgr.page.click(camera_ctrls_selector)
        await asyncio.sleep(2)
        
        # Zoom in fully until the zoom in button becomes disabled/greyed
        logger.info("Zooming in fully until '#zoomInButton' is disabled/greyed...")
        zoom_in_selector = "#zoomInButton"
        await browser_mgr.page.wait_for_selector(zoom_in_selector, timeout=5000)
        
        click_count = 0
        while True:
            zoom_in_button = browser_mgr.page.locator(zoom_in_selector)
            
            # Inspect zoom button attributes dynamically
            class_value = await zoom_in_button.get_attribute("class") or ""
            aria_disabled = await zoom_in_button.get_attribute("aria-disabled")
            disabled_attr = await zoom_in_button.get_attribute("disabled")
            
            logger.info(f"Button Attributes -> class: '{class_value}', aria-disabled: '{aria_disabled}', disabled: '{disabled_attr}'")
            
            # Stop if any disabled indicator is present (aria-disabled="true", disabled attribute, or greyed class)
            if aria_disabled == "true" or disabled_attr is not None or "OWB6Me" in class_value:
                logger.info("Zoom In button detected as greyed out/disabled.")
                break
                
            click_count += 1
            logger.info(f"Zooming in: Click {click_count}...")
            await zoom_in_button.click()
            await asyncio.sleep(1.2)
            
            # Absolute safety limit
            if click_count >= 15:
                logger.warning("Reached safety limit of 15 zoom clicks, stopping.")
                break
                
        # Zoom out once to be at 90% instead of 100%
        logger.info("Zooming out once to remain 1 level below max zoom (90%)...")
        zoom_out_button = browser_mgr.page.locator("#zoomOutButton")
        if await zoom_out_button.is_visible():
            await zoom_out_button.click()
            await asyncio.sleep(1.2)
            
        # Pause for 5 seconds for visual confirmation
        logger.info("Pausing for 5 seconds to display final centered zoom...")
        await asyncio.sleep(5)
        
        # Take coordinate zoom screenshot
        coord_ss_path = config.BASE_DIR / "coord_ss.png"
        await browser_mgr.page.screenshot(path=str(coord_ss_path))
        logger.info(f"Coordinates screenshot saved to: {coord_ss_path}")
        
        # 3. Check if target coordinate is inside the polygon (defining visual correctness)
        point = Point(TARGET_LON, TARGET_LAT)
        is_inside = poly_geom.contains(point)
        
        if is_inside:
            logger.info("=== VERDICT: TEST PASSED ===")
            print("\n🎉 SUCCESS: The target coordinate is geometrically inside the polygon polygon_02050!")
        else:
            logger.error("=== VERDICT: TEST FAILED ===")
            print("\n❌ FAILURE: The target coordinate is NOT inside the polygon polygon_02050.")
            
    except Exception as e:
        logger.error(f"Error during verification: {e}")
    finally:
        await browser_mgr.close()

if __name__ == "__main__":
    asyncio.run(verify_containment())
