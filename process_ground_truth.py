import asyncio
import math
import openpyxl
import easyocr
import xml.etree.ElementTree as ET
from shapely.geometry import Polygon, Point
from pathlib import Path
from browser_manager import BrowserManager
from maps_manager import MapsManager
import config
from config import logger

def calculate_distance(p1, p2):
    return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

def load_user_polygons(kml_path):
    """Loads all polygon geometries from the KML file into a dictionary."""
    logger.info("Loading user KML geometries...")
    tree = ET.parse(kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    poly_dict = {}
    for pm in root.findall('.//kml:Placemark', ns):
        name_el = pm.find('kml:name', ns)
        name = name_el.text.strip() if name_el is not None else ""
        if not name:
            continue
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
                            poly_dict[name] = Polygon(points)
    logger.info(f"Successfully loaded {len(poly_dict)} user polygons.")
    return poly_dict

def lat_lon_to_screen_pixels(lat, lon, center_lat, center_lon, zoom, img_width, img_height):
    n = 2.0 ** zoom
    
    px = (lon + 180.0) / 360.0 * n * 256.0
    lat_rad = math.radians(lat)
    py = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n * 256.0
    
    center_px = (center_lon + 180.0) / 360.0 * n * 256.0
    center_lat_rad = math.radians(center_lat)
    center_py = (1.0 - math.asinh(math.tan(center_lat_rad)) / math.pi) / 2.0 * n * 256.0
    
    dx = px - center_px
    dy = py - center_py
    
    screen_x = (img_width / 2) + dx
    screen_y = (img_height / 2) + dy
    
    return screen_x, screen_y

async def extract_name_from_map(page, reader, url, poly_geom, poly_lat, poly_lon, poly_id, prefix):
    import asyncio
    logger.info(f"[{prefix}] Navigating to {url}")
    await page.goto(url, timeout=config.TIMEOUT_PAGE_LOAD)
    
    # Wait for the map to settle
    await asyncio.sleep(5)
    
    # Try to collapse side panel if it exists
    try:
        collapse_selectors = [".gYkzb button", "button.yra0jd", ".HzV7m-pbTTYe-bN97Pc-AHe6Kc", "div.suEOdc"]
        for sel in collapse_selectors:
            collapse_btn = page.locator(sel).first
            if await collapse_btn.is_visible():
                await collapse_btn.click(force=True)
                logger.info(f"[{prefix}] Clicked collapse button {sel}")
                break
        await asyncio.sleep(2)
    except Exception as e:
        logger.debug(f"[{prefix}] Side panel collapse failed: {e}")
        
    screenshot_path = config.SCREENSHOTS_DIR / f"gt_{prefix}_{poly_id}.png"
    await page.screenshot(path=str(screenshot_path))
    logger.info(f"[{prefix}] Captured screenshot at {screenshot_path}")
    
    logger.info(f"[{prefix}] Running OCR detection...")
    results = reader.readtext(str(screenshot_path))
    
    if not results:
        logger.warning(f"[{prefix}] No text found on map.")
        return None, 0
        
    viewport = page.viewport_size
    img_width = viewport['width'] if viewport else 800
    img_height = viewport['height'] if viewport else 600
    img_center = (img_width / 2, img_height / 2)
    
    # Create a pixel-based Shapely Polygon from the KML geometry
    screen_polygon_coords = []
    for p_lon, p_lat in poly_geom.exterior.coords:
        sx, sy = lat_lon_to_screen_pixels(p_lat, p_lon, poly_lat, poly_lon, 21, img_width, img_height)
        screen_polygon_coords.append((sx, sy))
    screen_polygon = Polygon(screen_polygon_coords)
    
    valid_matches = []
    
    for (bbox, text, ocr_prob) in results:
        xs = [pt[0] for pt in bbox]
        ys = [pt[1] for pt in bbox]
        text_center_x = sum(xs) / 4
        text_center_y = sum(ys) / 4
        
        text_pt = Point(text_center_x, text_center_y)
        
        # Filter: Discard text that lies outside the actual polygon boundary
        if not screen_polygon.contains(text_pt):
            continue
            
        distance = calculate_distance(img_center, (text_center_x, text_center_y))
        max_expected_dist = 400
        dist_conf = max(0.0, 100.0 - (distance / max_expected_dist * 100.0))
        final_conf = (dist_conf * 0.7) + (ocr_prob * 100 * 0.3)
        
        logger.debug(f"[{prefix}] Detected '{text}' inside polygon at distance {distance:.1f}px (Confidence: {final_conf:.1f}%)")
        
        valid_matches.append((text, distance, final_conf))
            
    return valid_matches

async def process_ground_truth(start_row: int = 2, end_row: int = 250):
    excel_path = "/Users/allanjaisondsa/Downloads/annotation_automation/Data Annotation _ Polygon (2).xlsx"
    user_kml_path = "/Users/allanjaisondsa/Downloads/annotation_automation/extracted_kmz/doc.kml"
    
    logger.info("Initializing Ground Truth Extraction Pipeline...")
    
    # Initialize OCR reader
    logger.info("Loading EasyOCR model (this may take a moment)...")
    reader = easyocr.Reader(['en'], gpu=False)
    
    # 1. Load KML Polygons
    user_polys = load_user_polygons(user_kml_path)
    
    # 2. Load Excel
    try:
        wb = openpyxl.load_workbook(excel_path)
        sheet = wb['GTA | chandivali']
    except Exception as e:
        logger.error(f"Failed to load Excel file: {e}")
        return

    # 3. Init Browser
    browser_mgr = BrowserManager()
    await browser_mgr.start(headless=False)
    
    try:
        page = browser_mgr.page
        maps = MapsManager(page)
        config.SCREENSHOTS_DIR.mkdir(exist_ok=True)
        
        for row in range(start_row, end_row + 1):
            poly_id = sheet.cell(row=row, column=1).value
            coord_val = sheet.cell(row=row, column=2).value
            
            ground_truth = sheet.cell(row=row, column=3).value
            
            if not poly_id or not coord_val:
                continue
                
            if ground_truth and "Annotated" in str(sheet.cell(row=row, column=4).value):
                 logger.info(f"Row {row} [{poly_id}] already processed. Skipping.")
                 continue
                 
            logger.info(f"\n=== Ground Truth Extraction: Row {row} [{poly_id}] ===")
            
            # Step A: Extract coordinates
            try:
                parts = coord_val.split(",")
                row_lat = float(parts[0].strip())
                row_lon = float(parts[1].strip())
                point = Point(row_lon, row_lat)
            except Exception as e:
                logger.error(f"Row {row}: Error parsing coordinates '{coord_val}': {e}")
                continue
                
            # Step B: Check Containment
            poly_geom = user_polys.get(poly_id)
            if poly_geom is None:
                logger.warning(f"Row {row} [{poly_id}]: Geometry not found in KML. Skipping.")
                continue
                
            is_inside = poly_geom.contains(point)
            
            # Step C: Fetch Polygon Centroid (Latitude/Longitude)
            centroid = poly_geom.centroid
            poly_lat = centroid.y
            poly_lon = centroid.x
            logger.info(f"Row {row} [{poly_id}]: Extracted Centroid: ({poly_lat}, {poly_lon})")
            
            if not is_inside:
                logger.info(f"Row {row} [{poly_id}]: Coordinate is OUTSIDE the polygon. Using OSM Fallback workflow.")
                
                # OUTSIDE BRANCH: OSM -> Google Maps
                osm_url = f"https://www.openstreetmap.org/#map=19/{poly_lat}/{poly_lon}"
                matches = await extract_name_from_map(
                    page, reader, osm_url, poly_geom, poly_lat, poly_lon, poly_id, "osm"
                )
                
                if not matches:
                    logger.info(f"Row {row}: No name inside polygon on OSM. Falling back to Google Maps.")
                    gmaps_url = f"https://www.google.com/maps/place/{poly_lat},{poly_lon}/@{poly_lat},{poly_lon},21z"
                    matches = await extract_name_from_map(
                        page, reader, gmaps_url, poly_geom, poly_lat, poly_lon, poly_id, "gmaps"
                    )
                
                if len(matches) > 1:
                    logger.info(f"Row {row}: Multiple names found inside polygon. Marking to be reviewed.")
                    sheet.cell(row=row, column=3).value = "To be reviewed"
                    sheet.cell(row=row, column=5).value = 0
                elif len(matches) == 1:
                    best_text, _, best_confidence = matches[0]
                    logger.info(f"Row {row}: Single name found: '{best_text}' (Confidence: {best_confidence:.1f}%)")
                    sheet.cell(row=row, column=3).value = best_text
                    sheet.cell(row=row, column=5).value = round(best_confidence, 2)
                else:
                    logger.info(f"Row {row}: No text found completely inside the polygon boundaries on either map.")
                    sheet.cell(row=row, column=3).value = "Unknown"
                    sheet.cell(row=row, column=5).value = 0
                    
                # Atomic save to prevent corruption if script is killed
                import os
                temp_excel_path = str(excel_path) + ".tmp"
                wb.save(temp_excel_path)
                os.replace(temp_excel_path, excel_path)
                continue
                
            logger.info(f"Row {row} [{poly_id}]: Coordinate is INSIDE the polygon. Using Annotation Map workflow.")
            
            # --- INSIDE BRANCH: Annotation Map -> Google Maps ---
            
            # Stage 1: Annotation Map (My Maps)
            my_maps_url = f"https://www.google.com/maps/d/u/0/edit?mid=1M0Ztge__fuNlGBpdD825LX8xVBreJVg&ll={poly_lat}%2C{poly_lon}&z=21"
            matches = await extract_name_from_map(
                page, reader, my_maps_url, poly_geom, poly_lat, poly_lon, poly_id, "mymaps"
            )
            
            if not matches:
                # Stage 2: Standard Google Maps Fallback
                logger.info(f"Row {row}: No name inside polygon on Annotation Map. Falling back to Google Maps.")
                gmaps_url = f"https://www.google.com/maps/place/{poly_lat},{poly_lon}/@{poly_lat},{poly_lon},21z"
                matches = await extract_name_from_map(
                    page, reader, gmaps_url, poly_geom, poly_lat, poly_lon, poly_id, "gmaps"
                )
            
            if matches:
                # Pick the closest one
                best_match = min(matches, key=lambda x: x[1])
                best_text, _, best_confidence = best_match
                logger.info(f"Row {row}: Selected closest Ground Truth: '{best_text}' (Confidence: {best_confidence:.1f}%)")
                sheet.cell(row=row, column=3).value = best_text
                sheet.cell(row=row, column=5).value = round(best_confidence, 2)
            else:
                logger.info(f"Row {row}: No text found completely inside the polygon boundaries on either map.")
                sheet.cell(row=row, column=3).value = "Unknown"
                sheet.cell(row=row, column=5).value = 0
                
            # Atomic save to prevent corruption if script is killed
            import os
            temp_excel_path = str(excel_path) + ".tmp"
            wb.save(temp_excel_path)
            os.replace(temp_excel_path, excel_path)
            
    except Exception as e:
        logger.critical(f"Critical execution error: {e}")
    finally:
        await browser_mgr.close()
        logger.info("Service completed.")

if __name__ == "__main__":
    asyncio.run(process_ground_truth(start_row=251, end_row=500))
