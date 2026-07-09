import re
import xml.etree.ElementTree as ET
from shapely.geometry import Polygon
import openpyxl

def fill_relations_to_excel():
    excel_path = "/Users/allanjaisondsa/Downloads/annotation_automation/Data Annotation _ Polygon (2).xlsx"
    kml_path = "/Users/allanjaisondsa/Downloads/annotation_automation/extracted_kmz/doc.kml"
    
    print("Parsing KML geometries...")
    tree = ET.parse(kml_path)
    root = tree.getroot()
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    polys = {}
    
    for pm in root.findall('.//kml:Placemark', ns):
        name_el = pm.find('kml:name', ns)
        name = name_el.text.strip() if name_el is not None else ""
        if not name:
            continue
            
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
                    
    print("Loading Excel workbook...")
    wb = openpyxl.load_workbook(excel_path)
    sheet = wb['GTA | chandivali']
    
    start_row = 2
    end_row = 250
    updated_count = 0
    
    print(f"Analyzing parent-child relationships for all rows {start_row} to {end_row}...")
    for row in range(start_row, end_row + 1):
        poly_id = sheet.cell(row=row, column=1).value
        
        relation_tag = None
        
        if poly_id in polys:
            geom = polys[poly_id]
            is_child = False
            is_parent = False
            
            # 1. Check if it is a child (contained inside any other polygon)
            for other_name, other_geom in polys.items():
                if poly_id == other_name:
                    continue
                if other_geom.contains(geom):
                    is_child = True
                    break
            
            # 2. If it is NOT a child of any other polygon, it is a parent polygon by default
            if not is_child:
                is_parent = True
            else:
                # If it is a child, check if it also contains any other polygon (making it both)
                for other_name, other_geom in polys.items():
                    if poly_id == other_name:
                        continue
                    if geom.contains(other_geom):
                        is_parent = True
                        break
            
            # Assign exact user requested tags: "parent polygon" / "child polygon"
            if is_parent and is_child:
                relation_tag = "parent polygon, child polygon"
            elif is_parent:
                relation_tag = "parent polygon"
            elif is_child:
                relation_tag = "child polygon"
                
        # Write into Remark (Column E)
        sheet.cell(row=row, column=5).value = relation_tag
        if relation_tag:
            updated_count += 1
            print(f"Row {row} [{poly_id}]: {relation_tag}")
            
    wb.save(excel_path)
    print(f"\nSuccessfully updated relationships in Remark column for {updated_count} rows!")

if __name__ == "__main__":
    fill_relations_to_excel()
