import re
import sys
import xml.etree.ElementTree as ET
from shapely.geometry import Polygon, Point
import openpyxl

def load_user_polygons(kml_path):
    """Loads all polygon geometries from the KML file into a dictionary."""
    print("Loading user KML geometries...")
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
    print(f"Successfully loaded {len(poly_dict)} user polygons.")
    return poly_dict

import json
import urllib.request
import urllib.parse
import time
from geopy.distance import geodesic

def get_nearest_landmark(lat: float, lon: float, radius: int = 50) -> tuple:
    """Queries Overpass API for the nearest named POI to the given coordinates."""
    query = f"""
    [out:json];
    (
      node(around:{radius},{lat},{lon})["name"];
      way(around:{radius},{lat},{lon})["name"];
      relation(around:{radius},{lat},{lon})["name"];
    );
    out center;
    """
    
    url = "http://overpass-api.de/api/interpreter"
    data = urllib.parse.urlencode({'data': query}).encode('utf-8')
    headers = {'User-Agent': 'AnnotationAutomationBot/1.0'}
    
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as response:
                result = json.loads(response.read().decode('utf-8'))
                
                elements = result.get('elements', [])
                if not elements:
                    return None, None
                    
                closest_name = None
                min_dist = float('inf')
                
                for el in elements:
                    name = el.get('tags', {}).get('name', 'Unknown')
                    el_lat = el.get('lat') or el.get('center', {}).get('lat')
                    el_lon = el.get('lon') or el.get('center', {}).get('lon')
                    
                    if el_lat and el_lon:
                        dist = geodesic((lat, lon), (el_lat, el_lon)).meters
                        if dist < min_dist:
                            min_dist = dist
                            closest_name = name
                            
                return closest_name, min_dist
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                print(f"Overpass API error {e.code}, retrying in {3 * (attempt + 1)}s...")
                time.sleep(3 * (attempt + 1))
            else:
                print(f"Overpass API HTTP error: {e}")
                return None, None
        except Exception as e:
            print(f"Overpass API query failed: {e}, retrying...")
            time.sleep(3)
            
    print("Failed to get landmark after 3 attempts.")
    return None, None

def process_bulk_records(start_row=3, end_row=250):
    excel_path = "/Users/allanjaisondsa/Downloads/annotation_automation/Data Annotation _ Polygon (2).xlsx"
    user_kml_path = "/Users/allanjaisondsa/Downloads/annotation_automation/extracted_kmz/doc.kml"
    
    print(f"\n=== Processing Rows {start_row} to {end_row} ===")
    
    # 1. Load data assets
    user_polys = load_user_polygons(user_kml_path)
    
    # 2. Load Workbook
    wb = openpyxl.load_workbook(excel_path)
    sheet = wb['GTA | chandivali']
    
    inside_count = 0
    outside_count = 0
    missing_geom_count = 0
    
    # 3. Process loop
    for row in range(start_row, end_row + 1):
        poly_id = sheet.cell(row=row, column=1).value
        coord_val = sheet.cell(row=row, column=2).value
        
        if not poly_id or not coord_val:
            print(f"Row {row}: Missing Polygon ID or Coordinates. Skipping.")
            continue
            
        # Parse coordinates
        try:
            parts = coord_val.split(",")
            lat = float(parts[0].strip())
            lon = float(parts[1].strip())
            point = Point(lon, lat)
        except Exception as e:
            print(f"Row {row} [{poly_id}]: Error parsing coordinates '{coord_val}': {e}")
            continue
            
        # Verify containment
        poly_geom = user_polys.get(poly_id)
        if poly_geom is None:
            print(f"Row {row} [{poly_id}]: Geometry not found in KML. Skipping.")
            missing_geom_count += 1
            continue
            
        is_inside = poly_geom.contains(point)
        
        if is_inside:
            # Get Centroid of user polygon
            centroid = poly_geom.centroid
            poly_lat = centroid.y
            poly_lon = centroid.x
            
            # Query Overpass API with politeness delay
            time.sleep(1.2)  # Avoid 429 Too Many Requests
            best_name, best_dist = get_nearest_landmark(poly_lat, poly_lon, radius=50)
            
            if best_name:
                sheet.cell(row=row, column=3).value = best_name
                inside_count += 1
                print(f"Row {row} [{poly_id}]: INSIDE -> Overpass API Ground Truth: '{best_name}' (Distance: {best_dist:.1f}m)")
            else:
                print(f"Row {row} [{poly_id}]: INSIDE -> No OpenStreetMap POIs found within 50m of centroid.")
        else:
            print(f"Row {row} [{poly_id}]: OUTSIDE -> Skipped (outside polygon).")
            outside_count += 1
            
    # 4. Save workbook
    wb.save(excel_path)
    print("\n=== Processing Complete ===")
    print(f"Total Rows Target: {end_row - start_row + 1}")
    print(f"Inside & Annotated: {inside_count}")
    print(f"Outside & Skipped: {outside_count}")
    print(f"Missing Geometry: {missing_geom_count}")

if __name__ == "__main__":
    process_bulk_records(start_row=2, end_row=250)
