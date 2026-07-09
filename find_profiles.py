import os
from pathlib import Path

brave_path = Path("~/Library/Application Support/BraveSoftware/Brave-Browser").expanduser()
if brave_path.exists():
    print("Brave Browser Directory Content:")
    for x in brave_path.iterdir():
        if x.is_dir():
            # Check if directory name starts with Profile or is Default
            if x.name == "Default" or x.name.startswith("Profile"):
                print(f"  Found Profile Dir: {x.name}")
else:
    print("Brave not found")
