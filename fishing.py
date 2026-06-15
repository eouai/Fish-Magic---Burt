import os
home_path = os.path.normpath('C:\\Users\\Burt\\Downloads\\Fish Magic')
os.chdir(home_path)
import cv2
import time
import tqdm
import math
import config
import logging
import datetime
import threading
import pyautogui
import numpy as np
from collections import Counter
from PIL import Image, ImageEnhance, ImageFilter

# -----------------------------
# GLOBAL STATE
# -----------------------------
running = False
running_lock = threading.Lock()  # Thread safety for running flag
bot_thread = None
update_timer_callback = None  # callback for UI to display remaining time
overlay_callback = None  # callback to create overlay on main thread
hide_overlay_callback = None  # callback to hide overlay on main thread

# Constants



logging_path = os.path.normpath('C:\\Users\\Burt\\Downloads\\Fish Magic')
# logging_path = os.path.normpath('C:\\Users\\burtg\\Downloads\\Git\\logging')
logger = logging.getLogger(__name__)
logger_fn = '{}_logging.log'.format(datetime.datetime.now().strftime("%Y%m%d"))
logging.basicConfig(filename=os.path.join(logging_path,logger_fn), encoding='utf-8', level=logging.INFO)

# -----------------------------
# IMAGE PROCESSING FUNCTIONS
# -----------------------------

def adjust_image(image):
    """
    Apply image adjustments (brightness, contrast, blur, sharpen, gamma).
    Returns adjusted PIL Image.
    """
    if not isinstance(image, Image.Image):
        image = Image.fromarray(image)
    
    # Apply brightness
    if config.IMAGE_BRIGHTNESS != 0:
        enhancer = ImageEnhance.Brightness(image)
        # Convert -100 to 100 range to 0.0 to 2.0
        factor = 1.0 + (config.IMAGE_BRIGHTNESS / 100.0)
        image = enhancer.enhance(factor)
    
    # Apply contrast
    if config.IMAGE_CONTRAST != 0:
        enhancer = ImageEnhance.Contrast(image)
        # Convert -100 to 100 range to 0.0 to 2.0
        factor = 1.0 + (config.IMAGE_CONTRAST / 100.0)
        image = enhancer.enhance(factor)
    
    # Apply gamma correction
    if config.IMAGE_GAMMA != 1.0:
        # Gamma correction using lookup table
        gamma = config.IMAGE_GAMMA
        inv_gamma = 1.0 / gamma
        table = [((i / 255.0) ** inv_gamma) * 255 for i in range(256)]
        table = tuple(table)
        image = image.point(table)
    
    # Apply blur
    if config.IMAGE_BLUR > 0:
        image = image.filter(ImageFilter.GaussianBlur(radius=config.IMAGE_BLUR))
    
    # Apply sharpening
    if config.IMAGE_SHARPEN:
        image = image.filter(ImageFilter.SHARPEN)
    
    return image

# -----------------------------
# CORE FUNCTIONS
# -----------------------------

def _is_running():
    """Thread-safe check of running flag."""
    with running_lock:
        return running

def show_bite_region(x, y, w, h):
    """
    Show a green overlay box around the bobber while waiting for a bite.
    Uses callback to create overlay on main thread if available, otherwise skips.
    """
    global overlay_callback

    # Remove existing overlay if any (via callback)
    hide_bite_region()

    # If we have a callback to the main UI thread, use it
    if overlay_callback:
        try:
            overlay_callback(x, y, w, h)
        except Exception as e:
            print(f"Error creating bite overlay via callback: {e}")
    # Otherwise, skip the overlay (can't create Tkinter widgets from worker thread)

def hide_bite_region():
    """Hide the bite overlay. Uses callback if available."""
    global hide_overlay_callback
    
    if hide_overlay_callback:
        try:
            hide_overlay_callback()
        except Exception as e:
            print(f"Error hiding bite overlay: {e}")

def park_mouse():
    x = config.REGION[0] - 20
    y = config.REGION[1] - 20
    pyautogui.moveTo(x, y, duration=0.2)
    pyautogui.rightClick(x, y, duration=0.2)

def cast_fishing():
    pyautogui.press(config.FISHING_KEY)
    # Use smaller sleep increments to check running flag
    sleep_time = config.CAST_DELAY
    steps = max(1, int(sleep_time / 0.1))  # Check every 100ms
    for _ in range(steps):
        if not _is_running():
            break
        time.sleep(sleep_time / steps)

def flatten_list(nested_list):
    # recursively flatten list of lists - for flattening np image array
    for item in nested_list:
        # Check if the item is a list, but not a string (strings are iterable)
        if isinstance(item, list):
            yield from flatten_list(item)
        else:
            yield item
    return None

def get_ansi_color_code(r, g, b):
    # get ansi colo - for color output to terminal
    if r == g and g == b:
        if r < 8:
            return 16
        if r > 248:
            return 231
        return round(((r - 8) / 247) * 24) + 232
    return 16 + (36 * round(r / 255 * 5)) + (6 * round(g / 255 * 5)) + round(b / 255 * 5)

def get_color(r, g, b):
    return "\x1b[48;5;{}m \x1b[0m".format(int(get_ansi_color_code(r,g,b)))

def get_background_pixels():
    # get all pixels from base fishing area
    left = config.REGION[0]
    top = config.REGION[1]
    width = config.REGION[2]
    height = config.REGION[3]
    screenshot = pyautogui.screenshot(region=(left, top, width, height))
    background_pixels = np.asarray(screenshot)
    pixels_reshaped = background_pixels.reshape(-1, background_pixels.shape[2])
    unique_pixels = (np.unique(pixels_reshaped, axis=0))
    return unique_pixels

def delete_background_pixels(screenshot, first_cast=False):
    # remove pixel ranges defined from GREY_PIXELS_THRESHOLD & LOWER_GREEN & UPPER_GREEN
    screenshot_pixels = np.array(screenshot)
    pixel_threshold = config.GREY_PIXELS_THRESHOLD
    mask = np.all(screenshot_pixels<pixel_threshold,axis=2)
    screenshot_pixels[mask] = config.WHITE_RBG
    if first_cast:
        # cv2.namedWindow('FirstCastFiltered',cv2.WINDOW_NORMAL)
        # cv2.resizeWindow('FirstCastFiltered', config.REGION[2]+100,config.REGION[3]+100)
        # cv2.imshow('FirstCastFiltered', screenshot_pixels)
        test = Image.fromarray(screenshot_pixels)
        test.show()
    mask = cv2.inRange(screenshot_pixels,config.LOWER_GREEN,config.UPPER_GREEN)
    screenshot_pixels[mask>0] = config.WHITE_RBG
    if first_cast:
        # cv2.namedWindow('FirstCastFiltered',cv2.WINDOW_NORMAL)
        # cv2.resizeWindow('FirstCastFiltered', config.REGION[2]+100,config.REGION[3]+100)
        # cv2.imshow('FirstCastFiltered', screenshot_pixels)
        test = Image.fromarray(screenshot_pixels)
        test.show()
    if first_cast:
        print('Displaying initial color filtered images. Pausing 10 seconds to review...')
        time.sleep(10)
    return screenshot_pixels

def get_size_multiplier(this_h):
    # get dynamic box resize ratio, depending on where vertically the identified bobber is located
    width = config.REGION[2]
    box_size = width / config.BOX_SIZE_RATIO
    min_h = config.REGION[1] + box_size / 2
    max_h = config.REGION[1] + config.REGION[3] - box_size / 2
    max_slope_multiplier = config.MAX_SIZE_SLOPE_MULTIPLIER
    min_slope_multiplier = config.MIN_SIZE_SLOPE_MULTIPLIER
    slope = (max_slope_multiplier-min_slope_multiplier)/(max_h-min_h)
    intercept = min_slope_multiplier - (min_h * slope)
    size_multiplier = slope * this_h + intercept
    return size_multiplier

def get_mvmt_multiplier(this_h):
    # get dynamic mvmt multiplier ratio, depending on where vertically the identified bobber is located
    width = config.REGION[2]
    box_size = width / config.BOX_SIZE_RATIO
    min_h = config.REGION[1] + box_size / 2
    max_h = config.REGION[1] + config.REGION[3] - box_size / 2
    max_slope_multiplier = config.MAX_MVMT_SLOPE_MULTIPLIER
    min_slope_multiplier = config.MIN_MVMT_SLOPE_MULTIPLIER
    slope = (max_slope_multiplier-min_slope_multiplier)/(max_h-min_h)
    intercept = min_slope_multiplier - (min_h * slope)
    size_multiplier = slope * this_h + intercept
    return size_multiplier

def find_bobber(first_cast):
    # main method to located the bobber image, after casting
    start_time = time.time()
    if not config.BOBBER_IMAGE:
        # print("Warning: No bobber images configured")
        logging.warning('{}: Warning: No bobber images configured'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        return None
    left,top,width,height = config.REGION[0],config.REGION[1],config.REGION[2],config.REGION[3]
    # box_size = width / config.BOX_SIZE_RATIO
    if not first_cast:
        config.FISHING_COUNT += 1
    while time.time() - start_time < config.MAX_BOBBER_SEARCH_TIME and _is_running():
        if not _is_running():  # Check again before expensive operation
            return None
        # Try each confidence level for each image
        for img_fn,img_rgb in config.BOBBER_IMAGE.items():
            if not _is_running():  # Check between image searches
                return None
            # Try each confidence level (highest to lowest)
            for confidence_level in config.BOBBER_CONFIDENCE_LEVELS:
                if not _is_running():
                    return None
                try:
                    screenshot_orig = pyautogui.screenshot(region=(left, top, width, height))
                    screenshot_orig_pixels = np.array(screenshot_orig)
                    screenshot_filtered = delete_background_pixels(screenshot_orig,first_cast)
                    h,w = config.BASE_H,config.BASE_W
                    res = cv2.matchTemplate(screenshot_filtered, img_rgb, cv2.TM_CCOEFF_NORMED)
                    best_res = np.max(res)
                    if best_res >= confidence_level:
                        best_loc = np.where(res >= confidence_level)
                        avg_y = int(sum(best_loc[0])/len(best_loc[0]))
                        avg_x = int(sum(best_loc[1])/len(best_loc[1]))
                        this_screen_y_center = top + avg_y + h/2
                        size_multiplier = get_size_multiplier(this_screen_y_center)
                        mvmt_multiplier = get_mvmt_multiplier(this_screen_y_center)
                        adjusted_h = int(h * size_multiplier)
                        adjusted_w = int(w * (size_multiplier - (size_multiplier-1)/2))
                        center_y = avg_y + adjusted_h/config.CENTER_Y_ADJUST
                        center_x = avg_x + adjusted_w/config.CENTER_X_ADJUST
                        screen_y = int(top + center_y)
                        screen_x = int(left + center_x)
                        bobber_metadata = {'fishing_area_left': left, 'fishing_area_top': top, 'fishing_area_h': height,
                                           'fishing_area_w': width, 'bobber_x': avg_x,'bobber_y': avg_y,
                                           'bobber_adjusted_w': adjusted_w,'bobber_adjusted_h':adjusted_h,
                                           'file_name': img_fn, 'conf': best_res, 'bobber_screen_center_x': screen_x,
                                           'bobber_screen_center_y': screen_y, 'size_multiplier': size_multiplier,
                                           'mvmt_multiplier': mvmt_multiplier, 'cast_start_time': start_time}
                        
                        if first_cast:
                            loc = np.where(res>confidence_level)
                            loc = list(zip(*loc[::-1])) 
                            for pt in loc:
                                # pt is the top-left corner (x, y)
                                bottom_right = (pt[0] + adjusted_w, pt[1] + adjusted_h)
                                # Draw a green rectangle with a thickness of 2
                                cv2.rectangle(screenshot_orig_pixels, pt, bottom_right, (0, 255, 0), 2)
                            test = Image.fromarray(screenshot_orig_pixels)
                            test.show()
                        else:
                            config.BOBBER_FOUND_COUNTS[img_fn] = config.BOBBER_FOUND_COUNTS.get(img_fn,0) + 1
                            end_time = time.time()
                            find_bobber_duration = end_time - start_time
                            bobber_metadata['find_bobber_duration'] = find_bobber_duration
                        return bobber_metadata

                except pyautogui.ImageNotFoundException:
                    # print('not found:',confidence_level)
                    pass
                except Exception as e:
                    # Handle other errors (file not found, etc.)
                    # print(f"Error searching for bobber: {e}")
                    logging.warning('{}: Error searching for bobber: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),str(e)))
        # print('Error searching for bobber. Images searched:',len(config.BOBBER_IMAGE),\
        #       'Lowest conf interval attempted:',min(config.BOBBER_CONFIDENCE_LEVELS))
        logging.warning('{}: Error searching for bobber. Images searched: {}  Lowest conf interval attempted: {}'.format(\
                        datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),len(config.BOBBER_IMAGE),min(config.BOBBER_CONFIDENCE_LEVELS)))
        return None

def wait_for_bite(bobber_metadata):
    # after finding the bobber - continously sample the found area, looking for movement - aka bite
    adjusted_h = bobber_metadata.get('bobber_adjusted_h')
    adjusted_w = bobber_metadata.get('bobber_adjusted_w')
    fishing_area_left = bobber_metadata.get('fishing_area_left')
    fishing_area_top = bobber_metadata.get('fishing_area_top')
    fishing_area_h = bobber_metadata.get('fishing_area_h')
    fishing_area_w = bobber_metadata.get('fishing_area_w')
    center_x = bobber_metadata.get('bobber_screen_center_x')
    center_y = bobber_metadata.get('bobber_screen_center_y')
    size_multiplier = bobber_metadata.get('size_multiplier')
    mvmt_multiplier = bobber_metadata.get('mvmt_multiplier')
    adjusted_h = int(adjusted_h * size_multiplier)
    adjusted_w = int(adjusted_w * size_multiplier)
    bobber_x = int(center_x - adjusted_w/2)
    bobber_y = int(center_y - adjusted_h/2)
    base_movement_threshold = config.MOVEMENT_THRESHOLD
    adjusted_movement = base_movement_threshold * mvmt_multiplier

    # Ensure coordinates are valid
    if fishing_area_left < 0 or fishing_area_top < 0 or fishing_area_w <= 0 or fishing_area_h <= 0:
        # print(f"Invalid bite region coordinates: ({left}, {top}, {width}, {height})")
        logging.warning('{}: Invalid bite region coordinates: {}, {}, {}, {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),\
                                                                                     fishing_area_left,fishing_area_top,fishing_area_w,fishing_area_h))
        return False

    # Show the bite overlay while monitoring
    show_bite_region(center_x, center_y, adjusted_w, adjusted_h)

    prev_frame = None
    start = time.time()

    while time.time() - start < config.BITE_TIMEOUT and _is_running():
        if not _is_running():  # Check before expensive operations
            break
        try:
            screenshot = pyautogui.screenshot(region=(bobber_x, bobber_y, adjusted_w, adjusted_h))
            if not _is_running():  # Check after screenshot
                break
            
            # Apply image adjustments
            screenshot = adjust_image(screenshot)
            
            # Convert to numpy array and then to grayscale
            gray = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2GRAY)

            if prev_frame is not None:
                diff = cv2.absdiff(prev_frame, gray)
                movement = np.sum(diff)
                if movement > adjusted_movement:
                    hide_bite_region()
                    # print("🐟 Bite detected! movement_threshold:",adjusted_movement)
                    logging.info('{}: 🐟 Bite detected! movement_threshold: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),adjusted_movement))
                    return True

            prev_frame = gray
            # Use smaller sleep increments to check running flag more frequently
            sleep_time = config.CHECK_INTERVAL
            steps = max(1, int(sleep_time / 0.01))  # Check every 10ms
            for _ in range(steps):
                if not _is_running():
                    break
                time.sleep(sleep_time / steps)
        except Exception as e:
            # print(f"Error in wait_for_bite: {e}")
            logging.warning('{}: Error in wait_for_bite: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),str(e)))
            # Check running flag during error recovery
            if not _is_running():
                break
            time.sleep(0.1)
            continue

    hide_bite_region()
    return False

def loot_fish(x, y):
    if not _is_running():
        return
    # Use smaller sleep increments to check running flag
    steps_before = int(config.LOOT_DELAY_BEFORE / 0.1)
    for _ in range(steps_before):
        if not _is_running():
            return
        time.sleep(0.1)
    if not _is_running():
        return
    pyautogui.rightClick(x, y)
    # Use smaller sleep increments to check running flag
    steps_after = int(config.LOOT_DELAY_AFTER / 0.1)
    for _ in range(steps_after):
        if not _is_running():
            return
        time.sleep(0.1)


# -----------------------------
# MAIN LOOP
# -----------------------------

def fishing_loop():
    global running
    # print("🎣 Fishing bot running...")
    logging.info('{}: 🎣 Fishing bot running...'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    start_time = time.time()
    max_runtime = config.RUN_TIME_MINUTES * 60 if config.RUN_TIME_MINUTES > 0 else float('inf')

    while _is_running():
        elapsed = time.time() - start_time
        remaining = max_runtime - elapsed

        # Update UI timer if callback is set
        if update_timer_callback:
            try:
                update_timer_callback(int(max(0, remaining)))
            except Exception:
                pass

        if remaining <= 0:
            # print("⏰ Max runtime reached.")
            logging.info('{}: ⏰ Max runtime reached..'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            break

        try:
            if not _is_running():  # Check before starting new cycle
                break
            # background_pixels = get_background_pixels()
            park_mouse()
            if not _is_running():  # Check after park_mouse
                break
            cast_fishing()
            if not _is_running():  # Check after cast
                break

            bobber_metadata = find_bobber(config.FIRST_CAST)
            # first_cast = False
            if bobber_metadata is None and _is_running():
                continue

            bobber_confidence = bobber_metadata.get('conf')
            x = bobber_metadata.get('bobber_screen_center_x')
            y = bobber_metadata.get('bobber_screen_center_y')
            # print(f"Bobber found at ({x}, {y}) with confidence: {bobber_confidence}")
            logging.info('{}: Bobber found at {}, {} with confidence: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),x,y,bobber_confidence))

            if wait_for_bite(bobber_metadata) and _is_running():
                if bobber_metadata is not None:
                    bobber_file = bobber_metadata.get('file_name')
                if config.FIRST_CAST:
                    config.FIRST_CAST = False
                    print('Displaying initial identified bobber. Pausing 10 seconds to review...')
                    time.sleep(10)
                else:
                    config.BITE_DETECTED_COUNTS[bobber_file] = config.BITE_DETECTED_COUNTS.get(bobber_file,0) + 1
                    bite_time = time.time()
                    duration_until_bite = bite_time - bobber_metadata.get('cast_start_time')
                    config.DETECT_BITE_DURATIONS.append(duration_until_bite)
                    config.BOBBER_FOUND_DURATIONS.append(bobber_metadata.get('find_bobber_duration'))
                    loot_fish(x, y)

            if config.FISHING_COUNT % 10 == 0:
                fastest_catch = round(min(config.DETECT_BITE_DURATIONS),1)
                slowest_catch = round(max(config.DETECT_BITE_DURATIONS),1)
                avg_catch = round(sum(config.DETECT_BITE_DURATIONS)/len(config.DETECT_BITE_DURATIONS),1)
                fastest_bobber_found = round(min(config.BOBBER_FOUND_DURATIONS),2)
                slowest_bobber_found = round(max(config.BOBBER_FOUND_DURATIONS),2)
                avg_bobber_found = round(sum(config.BOBBER_FOUND_DURATIONS)/len(config.BOBBER_FOUND_DURATIONS),2)
                print('Total casts:',config.FISHING_COUNT)
                logging.info('{}: Total casts: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),config.FISHING_COUNT))
                print('Bobber found counts:',config.BOBBER_FOUND_COUNTS)
                logging.info('{}: Bobber found counts: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),str(config.BOBBER_FOUND_COUNTS)))
                print('Bite detected counts:',config.BITE_DETECTED_COUNTS)
                logging.info('{}: Bite detected counts: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),str(config.BITE_DETECTED_COUNTS)))
                summary_str = "fastest-catch: {}s avg-catch: {}s slowest-catch: {}s".format(fastest_catch,avg_catch,slowest_catch)
                print(summary_str)
                logging.info('{}: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),summary_str))
                summary_str = "fastest-bobber-found: {}s avg-bobber-found: {}s slowest-bobber-found: {}s".format(fastest_bobber_found,avg_bobber_found,slowest_bobber_found)
                print(summary_str)
                logging.info('{}: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),summary_str))
                now = datetime.datetime.now()
                now_str = datetime.datetime.strftime(now,"%Y-%m-%d %H:%M:%S")
                elapsed_hours = math.floor(elapsed/60/60)
                elapsed_mins = math.floor((elapsed-elapsed_hours*3600)/60)
                elapsed_str = 'duration: ' + str(elapsed_hours) + ' hours ' + str(elapsed_mins) + \
                    ' mins ' + str(math.floor(elapsed-(elapsed_hours*3600)-(elapsed_mins*60))) + ' sec'
                print(now_str, elapsed_str)
                logging.info('{}: {}'.format(now_str,elapsed_str))


        except Exception as e:
            # print(f"Error: {e}")
            logging.warning('{}: Error: {}'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),str(e)))
            if not _is_running():  # Check during error recovery
                break
            # Use smaller sleep increments to check running flag
            for _ in range(10):  # 1 second = 10 * 0.1
                if not _is_running():
                    break
                time.sleep(0.1)
            continue

    with running_lock:
        running = False
    # print("⛔ Fishing bot stopped.")
    logging.info('{}: ⛔ Fishing bot stopped.'.format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    
# -----------------------------
# START/STOP CONTROL FOR UI
# -----------------------------

def start_bot():
    """Start the fishing bot in a separate thread."""
    global running, bot_thread
    with running_lock:
        if running:
            return
        running = True
    bot_thread = threading.Thread(target=fishing_loop, daemon=True)
    bot_thread.start()

def stop_bot():
    """Stop the fishing bot. This sets the running flag to False."""
    global running
    with running_lock:
        running = False
    print("🛑 Stop signal received, shutting down...")

def set_timer_callback(callback):
    global update_timer_callback
    update_timer_callback = callback

def set_overlay_callback(callback):
    """Set a callback function to create overlays on the main UI thread.
    Callback should accept (x, y, size) parameters and return the window object.
    """
    global overlay_callback
    overlay_callback = callback

def set_hide_overlay_callback(callback):
    """Set a callback function to hide overlays on the main UI thread."""
    global hide_overlay_callback
    hide_overlay_callback = callback

# -----------------------------
# ENTRY POINT (optional)
# -----------------------------

if __name__ == "__main__":
    print("Fishing bot ready. Start with start_bot() from UI.")
    # Keep script alive if run directly (for testing)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        stop_bot()
        print("Bot stopped by user.")


"""
        # best_confidence_level = max([this_result[2] for this_result in located_images])
        xs = [int(x[0]) for x in located_images]
        ys = [int(y[1]) for y in located_images]
        ws = [box[3][2] for box in located_images]
        hs = [box[3][3] for box in located_images]
        avg_x = round(sum(xs) / len(located_images),1)
        avg_y = round(sum(ys) / len(located_images),1)
        avg_w = sum(ws) / len(located_images)
        avg_h = sum(hs) / len(located_images)
        lowest_error = 100
        best_box = None
        best_image_file = None
        this_bobber = None
        for this_result in located_images:
            # this_confidence_level = this_result[2]
            this_box = this_result[3]
            this_x = this_result[0]
            this_y = this_result[1]
            this_w = this_box[2]
            this_h = this_box[3]
            this_image_file = this_result[4]
            this_error = abs((this_x-avg_x)/avg_x)
            this_error += abs((this_y-avg_y)/avg_y)
            this_error += abs((this_w-avg_w)/avg_w)
            this_error += abs((this_h-avg_h)/avg_h)
            lowest_error = min(lowest_error,this_error)
            if this_error == lowest_error:
                best_box = this_box
                best_image_file = this_image_file.split('\\')[-1]
                this_bobber = {'x':best_box.left,'y':best_box.top,'w':best_box.width,'h':best_box.height,'file':best_image_file}
        print("x's:",xs,"avg_x:",avg_x,"y's:",ys,"avg_y:",avg_y,"best:",best_box.left,best_box.top,'image:',best_image_file)
        config.FISHING_COUNT += 1
        BOBBER_FOUND_COUNTS[best_image_file] = BOBBER_FOUND_COUNTS.get(best_image_file,0) + 1
        return pyautogui.center(best_box), this_bobber
        # if this_confidence_level == best_confidence_level:
        #     box = this_result[3]
        #     return pyautogui.center(box)
        
        # Use smaller sleep increments to check running flag more frequently
        for _ in range(10):  # 0.2 seconds = 10 * 0.02
            if not _is_running():
                return None
            time.sleep(0.02)
    return None
"""

"""
    template = BOBBER_IMAGE[-1]
    h,w = template.shape[:-1]
    threshold = .5
    res = cv2.matchTemplate(screenshot_pixels, template, cv2.TM_CCOEFF_NORMED)
    loc = np.where(res >= threshold)
    
    for pt in zip(*loc[::-1]): # Switch columns and rows
        cv2.rectangle(screenshot_pixels, pt, (pt[0] + w, pt[1] + h), (0, 0, 255), 2)
        print(f"Match found at coordinates: {pt}")
    test = Image.fromarray(screenshot_pixels)
    test
    
    
    
    
    pixels_reshaped = screenshot_pixels.reshape(-1, screenshot_pixels.shape[2])
    unique_pixels = (np.unique(pixels_reshaped, axis=0))
    print(len(unique_pixels))
    first = []
    second = []
    third = []
    for px in unique_pixels:
        first.append(px[0])
        second.append(px[1])
        third.append(px[2])
    first_c = Counter(first)
    print(first_c.most_common(10))
    second_c = Counter(second)
    print(second_c.most_common(10))
    third_c = Counter(third)
    print(third_c.most_common(10))
    
    screenshot_reshaped = screenshot_pixels.reshape(-1,screenshot_pixels.shape[2])
    screenshot_unique = np.unique(screenshot_reshaped, axis=0)
    pixels_to_delete = np.array([x for x in set(tuple(x) for x in background_pixels) & \
                                 set(tuple(x) for x in screenshot_unique)])
    test_res = []
    for h in tqdm.tqdm(screenshot_pixels):
        for w in h:
            test_res.append(w in pixels_to_delete)
        break
    # for pixel in pixels_to_delete:
    #     mask = np.all(img_pixels == pixels_to_delete,axis=2)
    #     img_pixels[mask] = white_rgb
    #     # img_pixels[np.all(img_pixels == pixels_to_delete), axis=-1] = white_rgb
    return None
"""

        # for y in range(0, test.height):
        #     for x in range(0,test.width):
        #         pix = screenshot_pixels[x][y]
        #         print(get_color(pix[0], pix[1], pix[2]), sep='', end='')
        # print()
        
                            
                    # box = pyautogui.locateOnScreen(
                    #     image_file,
                    #     region=config.REGION,
                    #     confidence=confidence_level,
                    #     grayscale=True
                    #  )
                    # print('found:',confidence_level, 'image:',image_file, 'x:',box.left,'y:',box.top)
                    # located_images.append([box.left,box.top,confidence_level,box,image_file])
                    # show_bite_region(box.left, box.top, size=BOBBER_REGION_SIZE)
                    # break
                    # if box:
                    #     return pyautogui.center(box)