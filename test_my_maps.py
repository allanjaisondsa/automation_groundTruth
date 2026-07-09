import asyncio
from playwright.async_api import async_playwright

async def inspect_my_maps():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        url = "https://www.google.com/maps/d/u/0/edit?mid=1rVfOQCFC3gWskPqP6MwFq3r8obvq-3c&ll=12.953414468932817%2C77.70820217990742&z=21"
        print(f"Navigating to: {url}")
        await page.goto(url, timeout=45000)
        
        # Wait for map loading
        await asyncio.sleep(5)
        
        # Capture current page source and search for zoom/scale classes
        content = await page.content()
        
        # Let's save a screenshot to see what it looks like
        await page.screenshot(path="my_maps_debug.png")
        print("Debug screenshot saved as my_maps_debug.png")
        
        # Find elements containing text like 'm' or 'ft' or check for zoom controls
        # Typically zoom controls are inside class containing 'zoom' or '+/-'
        zoom_in_btn = await page.query_selector("[title='Zoom In'], [aria-label='Zoom in'], .zoom-in")
        if zoom_in_btn:
            print("Found zoom-in button!")
        else:
            print("Zoom-in button not found with simple selectors.")
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect_my_maps())
