import xml.etree.ElementTree as ET
from shapely.geometry import Polygon
import csv
import re

def extract_parent_child_relations():
    kml_path = "/Users/allanjaisondsa/Downloads/annotation_automation/extracted_kmz/doc.kml"
    output_csv = "/Users/allanjaisondsa/Downloads/parent_child_relations.csv"
    
    print("Parsing KML geometries...")
    tree = ET.parse(kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    polys = {}
    names_dict = {} # Map polygon_id to description name
    
    for pm in root.findall('.//kml:Placemark', ns):
        name_el = pm.find('kml:name', ns)
        name = name_el.text.strip() if name_el is not None else ""
        if not name:
            continue
            
        desc_el = pm.find('kml:description', ns)
        if desc_el is not None and desc_el.text:
            match = re.search(r'polygon_name:\s*([^<]+)', desc_el.text)
            if match:
                names_dict[name] = match.group(1).strip()
                
        poly_el = pm.find('.//kml:Polygon', ns)
        if poly_el is not None:
            coords_el = poly_el.find('.//kml:coordinates', ns)
            if coords_el is not None and coords_el.text:
                coords_str = coords_el.text.strip()
                pts = []
                for p in coords_str.split():
                    parts = p.split(',')
                    if len(parts) >= 2:
                        pts.append((float(parts[0]), float(parts[1])))
                if len(pts) >= 3:
                    polys[name] = Polygon(pts)
                    
    print(f"Loaded {len(polys)} polygons for relationship checking.")
    
    # Check sheet target polygons (2 to 250 in sheet corresponds to polygon_00001 to polygon_00249)
    target_names = [f"polygon_{i:05d}" for i in range(1, 250)]
    
    relations = []
    
    for name in target_names:
        if name not in polys:
            continue
        geom = polys[name]
        name_title = names_dict.get(name, "Unknown Name")
        
        # Check parents (polygons that contain this target polygon)
        for other_name, other_geom in polys.items():
            if name == other_name:
                continue
            if other_geom.contains(geom):
                other_title = names_dict.get(other_name, "Unknown Name")
                relations.append({
                    "Target Polygon ID": name,
                    "Target Name": name_title,
                    "Relation": "Child of",
                    "Related Polygon ID": other_name,
                    "Related Name": other_title
                })
            elif geom.contains(other_geom):
                other_title = names_dict.get(other_name, "Unknown Name")
                relations.append({
                    "Target Polygon ID": name,
                    "Target Name": name_title,
                    "Relation": "Parent of",
                    "Related Polygon ID": other_name,
                    "Related Name": other_title
                })
                
    # Sort relations by Target Polygon ID
    relations = sorted(relations, key=lambda x: x["Target Polygon ID"])
    
    # Write to CSV
    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        fieldnames = ["Target Polygon ID", "Target Name", "Relation", "Related Polygon ID", "Related Name"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(relations)
        
    print(f"Successfully saved {len(relations)} relations to: {output_csv}")
    
    # Print the first 15 relations for display
    print("\n=== Sample Relations ===")
    for rel in relations[:15]:
        print(f"{rel['Target Polygon ID']} ({rel['Target Name']}) -> {rel['Relation']} -> {rel['Related Polygon ID']} ({rel['Related Name']})")

if __name__ == "__main__":
    extract_parent_child_relations()
