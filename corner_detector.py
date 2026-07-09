import json
import urllib.request
import cv2
import numpy as np
from PIL import Image
import config
from config import logger

class CornerDetector:
    def __init__(self):
        self.api_key = config.VISION_API_KEY
        self.api_url = config.VISION_API_URL

    def detect_corners(self, image_path: str) -> list:
        """
        Main interface to detect the 4 outer roof corners of the building.
        First tries OpenCV, and falls back to a Vision Model if CV confidence is low.
        
        Args:
            image_path (str): Path to the Google Maps footprint screenshot.
            
        Returns:
            list: List of 4 coordinate dicts/tuples ordered clockwise.
        """
        logger.info(f"Analyzing image for roof corners: {image_path}")
        
        # 1. Try OpenCV detection first
        corners, confidence = self._detect_via_opencv(image_path)
        
        if confidence == "high" and len(corners) == 4:
            logger.info("High confidence OpenCV corner detection achieved.")
            return self._order_points_clockwise(corners)
            
        # 2. Fallback to Vision LLM if confidence is low and API key is provided
        logger.warning(f"OpenCV confidence is low ({confidence}). Attempting Vision Model fallback...")
        if self.api_key:
            llm_corners = self._detect_via_vision_model(image_path)
            if len(llm_corners) == 4:
                logger.info("Vision Model corner detection achieved.")
                return self._order_points_clockwise(llm_corners)
        else:
            logger.info("No Vision API key configured. Returning best guess from OpenCV.")
            
        # Return fallback/best guess or mock values if both fail
        if len(corners) == 4:
            return self._order_points_clockwise(corners)
            
        # Standard mock fallback corner coordinates relative to center of page
        logger.warning("All detection methods failed. Returning standard default square layout around center.")
        h, w = 600, 800  # Assumed default dimensions
        cx, cy = w // 2, h // 2
        default_corners = [(cx - 50, cy - 50), (cx + 50, cy - 50), (cx + 50, cy + 50), (cx - 50, cy + 50)]
        return default_corners

    def _detect_via_opencv(self, image_path: str) -> tuple:
        """Processes image with OpenCV filters to find building roof corners."""
        try:
            img = cv2.imread(image_path)
            if img is None:
                return [], "none"
                
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            # Apply Gaussian Blur to smooth noise
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            
            # Apply Otsu's thresholding
            _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # Morphological operations to clean up background
            kernel = np.ones((5,5), np.uint8)
            cleaned = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
            
            # Edge detection
            edges = cv2.Canny(cleaned, 50, 150)
            
            # Find contours
            contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if not contours:
                return [], "low"
                
            # Get center of the image
            height, width = img.shape[:2]
            img_center = (width // 2, height // 2)
            
            # Find the contour closest to the center
            best_contour = None
            min_dist = float('inf')
            
            for cnt in contours:
                M = cv2.moments(cnt)
                if M["m00"] > 500:  # Minimum area threshold
                    cX = int(M["m10"] / M["m00"])
                    cY = int(M["m01"] / M["m00"])
                    dist = np.sqrt((cX - img_center[0])**2 + (cY - img_center[1])**2)
                    if dist < min_dist:
                        min_dist = dist
                        best_contour = cnt
                        
            if best_contour is not None:
                # Approximate the contour to a polygon
                epsilon = 0.04 * cv2.arcLength(best_contour, True)
                approx = cv2.approxPolyDP(best_contour, epsilon, True)
                
                # If we get exactly 4 points, confidence is high
                if len(approx) == 4:
                    pts = [tuple(pt[0]) for pt in approx]
                    return pts, "high"
                else:
                    pts = [tuple(pt[0]) for pt in approx]
                    return pts[:4], "low"  # return best 4 if possible
                    
        except Exception as e:
            logger.error(f"OpenCV detection failed: {e}")
            
        return [], "none"

    def _detect_via_vision_model(self, image_path: str) -> list:
        """Sends screenshot to Vision API to detect roof corners."""
        logger.info("Invoking Vision API corner detection fallback...")
        # Since this runs locally on user's system, we write standard http request to hit API
        try:
            import base64
            with open(image_path, "rb") as image_file:
                encoded_image = base64.b64encode(image_file.read()).decode('utf-8')
                
            prompt = (
                "Locate the building's roof corners in this Google Maps snippet. "
                "Return exactly the 4 outermost corner coordinates of the main building's roof "
                "in pixels format: [{\"x\": x1, \"y\": y1}, ...]. Provide no other text."
            )
            
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
            
            payload = {
                "model": config.VISION_MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encoded_image}"}}
                        ]
                    }
                ],
                "max_tokens": 100
            }
            
            req = urllib.request.Request(
                self.api_url,
                data=json.dumps(payload).encode('utf-8'),
                headers=headers,
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=15) as response:
                res_data = json.loads(response.read().decode('utf-8'))
                content = res_data['choices'][0]['message']['content']
                # parse coordinate array out of text
                # Simple extraction: search for json array
                start_idx = content.find('[')
                end_idx = content.rfind(']') + 1
                if start_idx != -1 and end_idx != -1:
                    pts = json.loads(content[start_idx:end_idx])
                    return [(pt['x'], pt['y']) for pt in pts]
        except Exception as e:
            logger.error(f"Vision Model API call failed: {e}")
        return []

    def _order_points_clockwise(self, pts: list) -> list:
        """Orders a list of 4 points clockwise: top-left, top-right, bottom-right, bottom-left."""
        pts = np.array(pts, dtype="float32")
        # sum of coordinates: top-left has minimum sum, bottom-right has maximum sum
        s = pts.sum(axis=1)
        # difference between coordinates: top-right has minimum diff, bottom-left has maximum diff
        diff = np.diff(pts, axis=1)
        
        ordered = np.zeros((4, 2), dtype="float32")
        ordered[0] = pts[np.argmin(s)]        # Top-left
        ordered[2] = pts[np.argmax(s)]        # Bottom-right
        ordered[1] = pts[np.argmin(diff)]     # Top-right
        ordered[3] = pts[np.argmax(diff)]     # Bottom-left
        
        return [tuple(map(int, pt)) for pt in ordered]
