import re
import sys
import xml.etree.ElementTree as ET
from shapely.geometry import Polygon, Point
import openpyxl

def get_polygon_geometry_from_kml(kml_path, target_poly_id):
    """Parses a KML file and extracts the geometry of a specific polygon."""
    tree = ET.parse(kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    for pm in root.findall('.//kml:Placemark', ns):
        name_el = pm.find('kml:name', ns)
        name = name_el.text.strip() if name_el is not None else ""
        if name == target_poly_id:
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

def get_ground_truth_name_from_reference(ref_kml_path, target_poly_id):
    """Extracts the ground truth polygon name from description field of the reference KML."""
    tree = ET.parse(ref_kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    for pm in root.findall('.//kml:Placemark', ns):
        name_el = pm.find('kml:name', ns)
        name = name_el.text.strip() if name_el is not None else ""
        if name == target_poly_id:
            desc_el = pm.find('kml:description', ns)
            if desc_el is not None and desc_el.text:
                desc_text = desc_el.text
                # Find 'polygon_name: <name>' in description text
                match = re.search(r'polygon_name:\s*([^<]+)', desc_text)
                if match:
                    return match.group(1).strip()
    return None

def process_first_record():
    excel_path = "/Users/allanjaisondsa/Downloads/annotation_automation/Data Annotation _ Polygon (2).xlsx"
    user_kml_path = "/Users/allanjaisondsa/Downloads/annotation_automation/extracted_kmz/doc.kml"
    ref_kml_path = "/Users/allanjaisondsa/Downloads/chandivali_reference_map.kml"
    
    print("=== Processing First Record ===")
    
    # 1. Load Workbook
    wb = openpyxl.load_workbook(excel_path)
    sheet = wb['GTA | chandivali']
    
    # 2. Get first record data (Row 2)
    poly_id = sheet.cell(row=2, column=1).value
    coord_val = sheet.cell(row=2, column=2).value
    
    if not poly_id or not coord_val:
        print("Error: Missing values in row 2.")
        sys.exit(1)
        
    print(f"Row 2 Info -> Polygon ID: {poly_id}, Coordinates: {coord_val}")
    
    # Parse coordinates
    parts = coord_val.split(",")
    lat = float(parts[0].strip())
    lon = float(parts[1].strip())
    
    # 3. Check containment
    poly_geom = get_polygon_geometry_from_kml(user_kml_path, poly_id)
    if poly_geom is None:
        print(f"Error: Geometry for {poly_id} not found in user KML.")
        sys.exit(1)
        
    point = Point(lon, lat)
    is_inside = poly_geom.contains(point)
    print(f"Containment check (is centroid inside user polygon?): {is_inside}")
    
    if not is_inside:
        print(f"Centroid is outside the polygon. Skipping/ignoring record as requested.")
        sys.exit(0)
        
    # 4. Fetch ground truth name from reference map KML
    gt_name = get_ground_truth_name_from_reference(ref_kml_path, poly_id)
    print(f"Found Ground Truth Name in Reference Map: '{gt_name}'")
    
    if gt_name:
        # Write back to Excel
        sheet.cell(row=2, column=3).value = gt_name
        wb.save(excel_path)
        print(f"Successfully saved Ground Truth Name '{gt_name}' to row 2!")
    else:
        print("Warning: Ground Truth Name not found in reference map KML.")

if __name__ == "__main__":
    process_first_record()
