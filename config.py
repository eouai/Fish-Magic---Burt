import os
import sys
import cv2
import numpy as np
from pathlib import Path

FISHING_KEY = '1'
BOBBER_CONFIDENCE = 0.35  # Max confidence level
# Calculate confidence levels: max, max-0.03, max-0.06, max-0.09
BOBBER_CONFIDENCE_LEVELS = [0.35, 0.31999999999999995, 0.29, 0.26]

CAST_DELAY = 2
MAX_BOBBER_SEARCH_TIME = 2
BITE_TIMEOUT = 26
MOVEMENT_THRESHOLD = 17000
CHECK_INTERVAL = 0.01
REGION = (2000, 524, 500, 200)
RUN_TIME_MINUTES = 600
SHOW_REGION_OVERLAY = True
BOX_SIZE_RATIO = 10
WHITE_RBG = [255,255,255]
LOWER_GREEN = np.array([0,0,35])
UPPER_GREEN = np.array([255,255,255])
MAX_SIZE_SLOPE_MULTIPLIER = 1.6
MIN_SIZE_SLOPE_MULTIPLIER = 1.2
MAX_MVMT_SLOPE_MULTIPLIER = 2.5
MIN_MVMT_SLOPE_MULTIPLIER = 1
FIRST_CAST = True
BOBBER_FOUND_DURATIONS = []
DETECT_BITE_DURATIONS = []
BITE_DETECTED_COUNTS = {}
BOBBER_FOUND_COUNTS = {}
BOBBER_REGION_SIZE = 70
LOOT_DELAY_BEFORE = 0.5
LOOT_DELAY_AFTER = 1.0
BASE_H = 30
BASE_W = 45
CENTER_Y_ADJUST = 1.9
CENTER_X_ADJUST = 1.6
GREY_PIXELS_THRESHOLD = 50
# WC Best: Pixels: 50 lower green: 0,0,35  mvmt: 17500
# Zrm Daytime Best: Pixels: 35 lower green: 0,0,45 mvmt: 24000

# Image adjustment settings
IMAGE_BRIGHTNESS = 0
IMAGE_CONTRAST = 0
IMAGE_BLUR = 0
IMAGE_SHARPEN = False
IMAGE_GAMMA = 1.0

FISHING_COUNT = 0

# Load bobber images with error handling
# Handle both normal execution and PyInstaller bundled execution
if getattr(sys, 'frozen', False):
    # Running as compiled executable
    base_path = Path(sys._MEIPASS)
else:
    # Running as script
    base_path = Path(__file__).parent

BOBBER_FOLDER = os.path.join(base_path, "bobber")
bobber_image_paths = []

try:
    if os.path.exists(BOBBER_FOLDER) and os.path.isdir(BOBBER_FOLDER):
        bobber_image_paths = os.listdir(BOBBER_FOLDER)
        bobber_image_paths = [f for f in bobber_image_paths if f.endswith('.png')]
        bobber_image_paths = [os.path.join(BOBBER_FOLDER,f) for f in bobber_image_paths]
    else:
        print(f"Warning: Bobber folder not found at {BOBBER_FOLDER}")
except Exception as e:
    print(f"Error loading bobber images: {e}")
    bobber_image_paths = []

BOBBER_IMAGE = {}
for img in bobber_image_paths:
    img_name = img.split('\\')[-1]
    img_rgb = cv2.imread(img)
    BOBBER_IMAGE[img_name] = img_rgb
        