import asyncio
from browser_manager import BrowserManager
import config
from config import logger

async def inspect_add_to_map():
    browser_mgr = BrowserManager()
    await browser_mgr.start(headless=False)
    
    try:
        my_maps_url = "https://www.google.com/maps/d/u/0/edit?mid=1rVfOQCFC3gWskPqP6MwFq3r8obvq-3c"
        await browser_mgr.page.goto(my_maps_url, timeout=config.TIMEOUT_PAGE_LOAD)
        
        search_box_selector = 'input#mapsprosearch-field, input.tk3N6e-y4JFTd'
        await browser_mgr.page.wait_for_selector(search_box_selector, state="visible", timeout=15000)
        
        coords_query = "12.9558887, 77.71847"
        await browser_mgr.page.fill(search_box_selector, coords_query)
        await browser_mgr.page.press(search_box_selector, "ArrowDown")
        await browser_mgr.page.press(search_box_selector, "Enter")
        await asyncio.sleep(4)
        
        # Print details card HTML or check selectors
        logger.info("Checking details card buttons...")
        # Get all buttons or links inside the info card
        card_elements = await browser_mgr.page.query_selector_all("a, button, [role='button']")
        for el in card_elements:
            text = await el.text_content()
            title = await el.get_attribute("title")
            aria = await el.get_attribute("aria-label")
            html_class = await el.get_attribute("class")
            
            if text or title or aria:
                logger.info(f"El text: '{text}', title: '{title}', aria: '{aria}', class: '{html_class}'")
                
    except Exception as e:
        logger.error(f"Error: {e}")
    finally:
        await browser_mgr.close()

if __name__ == "__main__":
    asyncio.run(inspect_add_to_map())
