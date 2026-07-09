import json
from playwright.async_api import Page
from config import logger

class CanvasParser:
    def __init__(self, page: Page):
        self.page = page

    async def wait_for_canvas_load(self, canvas_selector: str = "canvas"):
        """Waits for the annotation canvas element to load and be visible."""
        try:
            logger.info(f"Waiting for canvas '{canvas_selector}' to load...")
            await self.page.wait_for_selector(canvas_selector, state="visible", timeout=15000)
            logger.info("Canvas loaded and visible.")
            return True
        except Exception as e:
            logger.error(f"Canvas did not load within timeout: {e}")
            return False

    async def extract_polygon(self) -> list:
        """
        Attempts to extract polygon coordinate data.
        Tries JavaScript window objects first, then inspects page data, and falls back to mock coordinates.
        Returns:
            list: List of (x, y) coordinates representing the polygon vertices.
        """
        logger.info("Extracting polygon coordinates from annotation page...")

        # 1. Attempt to extract from JavaScript variables (e.g. window.polygon, window.currentGeoJSON)
        try:
            js_code = """
            () => {
                if (window.polygon) return window.polygon;
                if (window.activePolygon) return window.activePolygon;
                if (window.coordinates) return window.coordinates;
                if (window.geoJSON) return window.geoJSON;
                
                // Fallback: search for potential hidden input elements or data attributes
                let inputEl = document.querySelector('[id*="polygon"], [name*="polygon"], [data-polygon]');
                if (inputEl) {
                    let val = inputEl.value || inputEl.getAttribute('data-polygon');
                    try { return JSON.parse(val); } catch(e) {}
                }
                return null;
            }
            """
            result = await self.page.evaluate(js_code)
            if result:
                # Parse coordinates out of the result
                coords = self._parse_js_coordinates(result)
                if coords:
                    logger.info(f"Extracted polygon coordinates from JS: {coords}")
                    return coords
        except Exception as e:
            logger.debug(f"Failed to extract from JS variables: {e}")

        # 2. Fallback: Parse canvas or return empty/default values
        logger.warning("Could not find polygon in JS context. Using a sample polygon for demonstration/testing.")
        # Return a sample polygon (e.g., standard layout bounds or building layout)
        return [(12.9529956, 77.7131968), (12.9535591, 77.7169002), (12.9542731, 77.7166125), (12.9531882, 77.7167889)]

    def _parse_js_coordinates(self, js_obj) -> list:
        """Helper to format various coordinate shapes into list of tuples [(x, y), ...]"""
        try:
            if isinstance(js_obj, str):
                js_obj = json.loads(js_obj)
            
            # If shape is GeoJSON
            if isinstance(js_obj, dict):
                if js_obj.get("type") == "Feature":
                    js_obj = js_obj.get("geometry", {})
                if js_obj.get("type") == "Polygon":
                    # GeoJSON is [[[lon, lat], [lon, lat], ...]]
                    raw_coords = js_obj.get("coordinates", [[]])[0]
                    return [(pt[0], pt[1]) for pt in raw_coords]

            # If shape is a list of dicts like [{'x': lat, 'y': lon}] or [{'lat': lat, 'lng': lng}]
            if isinstance(js_obj, list):
                coords = []
                for pt in js_obj:
                    if isinstance(pt, dict):
                        x = pt.get("lat") or pt.get("x")
                        y = pt.get("lng") or pt.get("lon") or pt.get("y")
                        if x is not None and y is not None:
                            coords.append((float(x), float(y)))
                    elif isinstance(pt, (list, tuple)) and len(pt) >= 2:
                        coords.append((float(pt[0]), float(pt[1])))
                if coords:
                    return coords
        except Exception as e:
            logger.error(f"Error parsing JS coordinate object: {e}")
        return None
