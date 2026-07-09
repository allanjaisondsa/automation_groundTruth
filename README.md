# Annotation Automation Service

A production-ready, modular automation tool built with **Python**, **Playwright**, **OpenCV**, and **Shapely** to automate image-based annotation tasks, verify pointers, capture building footprints on Google Maps, and extract roof corners.

---

## Features

1. **Browser Lifecycle & Authentication**: Clean Playwright configuration with login capabilities and crash recovery.
2. **Annotation Canvas Parsing**: Locates the annotation canvas and extracts polygon coordinates directly from JS state/API logs.
3. **Cursor Containment Checking**: Uses `shapely` to ensure the target cursor coordinate lies strictly inside the polygon before proceeding.
4. **Google Maps Geolocation**: Centers Google Maps at the polygon centroid coordinates and captures building footprint imagery.
5. **Computer Vision Roof Detection**: Uses OpenCV edge detection and polygon approximations to extract exactly 4 outer roof corners in clockwise order (with an optional Vision LLM API fallback).
6. **State Preservation**: Saves progress in a JSON state file (`automation_state.json`) so execution can safely resume if interrupted or if a crash occurs.
7. **Failure Logging**: Detailed execution log in `automation.log` and automated error screenshots saved to the `screenshots/` directory.

---

## Directory Structure

```text
annotation_automation/
├── config.py             # Configuration loader (.env wrapper)
├── browser_manager.py    # Playwright browser lifecycle manager
├── canvas_parser.py      # Selector & JS parsing on annotation pages
├── containment_checker.py # Shapely spatial containment validator
├── maps_manager.py       # Google Maps navigation & screenshot manager
├── corner_detector.py    # OpenCV & Vision LLM corner detection module
├── annotation_agent.py   # State machine orchestration loop
├── main.py               # Main service runner entrypoint
├── requirements.txt      # Python dependencies
├── .env.example          # Environment variables template
├── automation.log        # Service execution logs (generated at runtime)
├── screenshots/          # Screens saved on failure (generated at runtime)
└── tests/
    └── test_containment.py # Unit tests
```

---

## Setup & Installation

### 1. Configure Settings
Copy `.env.example` to `.env` and fill in your target values:
```bash
cp .env.example .env
```

Edit the `.env` settings:
* `ANNOTATION_URL`: The URL of your annotation platform.
* `ANNOTATION_USERNAME` / `ANNOTATION_PASSWORD`: Platform credentials.
* `VISION_API_KEY`: API key for GPT-4o or Gemini (optional fallback).

### 2. Install Dependencies
Install Python libraries and download Playwright browser binaries:
```bash
pip3 install -r requirements.txt
python3 -m playwright install chromium
```

---

## Usage

### Run Service
Run the main script to start the automation service. You can optionally pass the maximum number of items to process (e.g. run for exactly 1 item):
```bash
python3 main.py 1
```

### Run Visual Validation Test
Run the validation script to test a single cycle (geolocating on Google Maps, capturing the footprint, and saving an annotated corner image `test_output.png`):
```bash
python3 test_run.py
```

### Run Tests
Execute the unit tests using `pytest`:
```bash
python3 -m pytest tests/
```
