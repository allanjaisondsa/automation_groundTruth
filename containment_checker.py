from shapely.geometry import Polygon, Point
from config import logger

def is_point_inside_polygon(coords, point_x, point_y):
    """
    Checks if a given coordinate (point_x, point_y) lies inside the polygon.
    
    Args:
        coords: List of tuple pairs [(x1, y1), (x2, y2), ...] representing polygon corners.
        point_x: The X/Longitude coordinate of the point to check.
        point_y: The Y/Latitude coordinate of the point to check.
        
    Returns:
        bool: True if the point is strictly inside, False otherwise.
    """
    try:
        if len(coords) < 3:
            logger.warning(f"Polygon must have at least 3 points. Provided: {coords}")
            return False
            
        poly = Polygon(coords)
        pt = Point(point_x, point_y)
        
        # Check if polygon contains the point
        contains = poly.contains(pt)
        logger.info(f"Containment check: Point ({point_x}, {point_y}) inside polygon? {contains}")
        return contains
    except Exception as e:
        logger.error(f"Error in containment checker: {e}")
        return False
