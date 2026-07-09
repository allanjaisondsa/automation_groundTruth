import asyncio
from browser_manager import BrowserManager
import config
from config import logger

async def download_sheet():
    logger.info("=== Downloading Google Sheet via Persistent Browser Context ===")
    
    browser_mgr = BrowserManager()
    await browser_mgr.start(headless=False)
    
    try:
        page = browser_mgr.page
        export_url = "https://docs.google.com/spreadsheets/d/1UnpMv4SE00kKrP4ZwtNNlzuUg5G5eJkL9Cn_Og1gGVs/export?format=csv&gid=557061188"
        
        logger.info(f"Navigating to export URL to trigger download: {export_url}")
        
        async with page.expect_download(timeout=30000) as download_info:
            await page.goto(export_url)
            
        download = await download_info.value
        download_path = "/Users/allanjaisondsa/Downloads/test_case_sheet.csv"
        await download.save_as(download_path)
        logger.info(f"Successfully downloaded Google Sheet to: {download_path}")
        
    except Exception as e:
        logger.error(f"Error downloading sheet: {e}")
    finally:
        await browser_mgr.close()

if __name__ == "__main__":
    asyncio.run(download_sheet())
