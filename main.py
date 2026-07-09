import asyncio
import sys
from annotation_agent import AnnotationAgent
from config import logger

async def main():
    logger.info("========================================")
    logger.info("Starting Annotation Automation Service...")
    logger.info("========================================")
    
    agent = AnnotationAgent()
    
    # Process up to 5 items for demonstration/testing
    max_items = 5
    if len(sys.argv) > 1:
        try:
            max_items = int(sys.argv[1])
        except ValueError:
            pass
            
    await agent.run(max_items=max_items)
    logger.info("Service completed.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Process interrupted by user. Exiting cleanly.")
    except Exception as e:
        logger.critical(f"Unhandled service exception: {e}")
