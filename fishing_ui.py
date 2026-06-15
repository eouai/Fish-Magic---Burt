import tkinter as tk
from tkinter import ttk
from pynput import mouse
import config
import fishing  # import our updated bot
import sys
import os
from pathlib import Path

overlay_window = None
bite_overlay_window = None
stop_timer_id = None

# -----------------------------
# REGION HANDLING
# -----------------------------

def set_region_click():
    status_label.config(text="Click top-left corner of region...")

    def on_click(x, y, button, pressed):
        if pressed:
            region_x.set(x)
            region_y.set(y)
            if region_w.get() <= 0:
                region_w.set(400)
            if region_h.get() <= 0:
                region_h.set(400)

            status_label.config(
                text=f"Region set to ({region_x.get()}, {region_y.get()}, {region_w.get()}, {region_h.get()})"
            )

            save_settings_to_config()
            show_region_overlay()
            listener.stop()

    listener = mouse.Listener(on_click=on_click)
    listener.start()


def save_settings_to_config():
    """Save current settings to config.py file."""
    try:
        x, y, w, h = int(region_x.get()), int(region_y.get()), int(region_w.get()), int(region_h.get())
        minutes = int(run_time_minutes.get())
        confidence = float(bobber_confidence.get())
        threshold = int(movement_threshold.get())
        brightness = int(image_brightness.get())
        contrast = int(image_contrast.get())
        blur = int(image_blur.get())
        sharpen = bool(image_sharpen.get())
        gamma = float(image_gamma.get())

        # Validation
        if w <= 0 or h <= 0:
            raise ValueError("Width and height must be positive")
        if minutes < 0:
            raise ValueError("Run time must be 0 or greater")
        if x < 0 or y < 0:
            raise ValueError("X and Y coordinates must be non-negative")
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("Bobber confidence must be between 0.0 and 1.0")
        if threshold <= 0:
            raise ValueError("Movement threshold must be positive")
        if not -100 <= brightness <= 100:
            raise ValueError("Brightness must be between -100 and 100")
        if not -100 <= contrast <= 100:
            raise ValueError("Contrast must be between -100 and 100")
        if not 0 <= blur <= 10:
            raise ValueError("Blur must be between 0 and 10")
        if not 0.1 <= gamma <= 3.0:
            raise ValueError("Gamma must be between 0.1 and 3.0")

        # Calculate confidence levels from max confidence
        confidence_levels = [
            confidence,
            max(0.0, confidence - 0.03),
            max(0.0, confidence - 0.06),
            max(0.0, confidence - 0.09)
        ]
        
        config.REGION = (x, y, w, h)
        config.RUN_TIME_MINUTES = minutes
        config.BOBBER_CONFIDENCE = confidence
        config.BOBBER_CONFIDENCE_LEVELS = confidence_levels
        config.MOVEMENT_THRESHOLD = threshold
        config.IMAGE_BRIGHTNESS = brightness
        config.IMAGE_CONTRAST = contrast
        config.IMAGE_BLUR = blur
        config.IMAGE_SHARPEN = sharpen
        config.IMAGE_GAMMA = gamma

        # Determine config file path (next to exe if compiled, or in script directory)
        if getattr(sys, 'frozen', False):
            # Running as compiled executable
            config_path = Path(sys.executable).parent / "config.py"
        else:
            # Running as script
            config_path = Path(__file__).parent / "config.py"
        
        # Read existing config file
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except FileNotFoundError:
            status_label.config(text="Error: config.py not found")
            return

        # Write updated config
        try:
            with open(config_path, "w", encoding="utf-8") as f:
                for i, line in enumerate(lines):
                    stripped = line.strip()
                    if stripped.startswith("REGION"):
                        f.write(f"REGION = {config.REGION}\n")
                    elif stripped.startswith("RUN_TIME_MINUTES"):
                        f.write(f"RUN_TIME_MINUTES = {minutes}\n")
                    elif stripped.startswith("BOBBER_CONFIDENCE_LEVELS"):
                        # Skip the old BOBBER_CONFIDENCE_LEVELS line, we'll write new one after BOBBER_CONFIDENCE
                        continue
                    elif stripped.startswith("#") and "confidence levels" in stripped.lower():
                        # Skip comment lines about confidence levels (they'll be rewritten)
                        continue
                    elif stripped.startswith("BOBBER_CONFIDENCE") and "=" in stripped and "LEVELS" not in stripped:
                        f.write(f"BOBBER_CONFIDENCE = {confidence}  # Max confidence level\n")
                        # Write the calculated confidence levels right after BOBBER_CONFIDENCE
                        f.write(f"# Calculate confidence levels: max, max-0.03, max-0.06, max-0.09\n")
                        f.write(f"BOBBER_CONFIDENCE_LEVELS = {confidence_levels}\n")
                    elif stripped.startswith("MOVEMENT_THRESHOLD"):
                        f.write(f"MOVEMENT_THRESHOLD = {threshold}\n")
                    elif stripped.startswith("IMAGE_BRIGHTNESS"):
                        f.write(f"IMAGE_BRIGHTNESS = {brightness}\n")
                    elif stripped.startswith("IMAGE_CONTRAST"):
                        f.write(f"IMAGE_CONTRAST = {contrast}\n")
                    elif stripped.startswith("IMAGE_BLUR"):
                        f.write(f"IMAGE_BLUR = {blur}\n")
                    elif stripped.startswith("IMAGE_SHARPEN"):
                        f.write(f"IMAGE_SHARPEN = {sharpen}\n")
                    elif stripped.startswith("IMAGE_GAMMA"):
                        f.write(f"IMAGE_GAMMA = {gamma}\n")
                    else:
                        f.write(line)
            status_label.config(text="Settings saved")
        except IOError as e:
            status_label.config(text=f"Error writing config: {e}")

    except ValueError as e:
        status_label.config(text=f"Invalid value: {e}")
    except Exception as e:
        status_label.config(text=f"Error saving settings: {e}")


def show_region_overlay():
    global overlay_window
    if overlay_window:
        hide_region_overlay()
        return

    overlay_window = tk.Toplevel(root)
    overlay_window.overrideredirect(True)
    overlay_window.attributes("-topmost", True)
    TRANSPARENT_COLOR = "magenta"
    overlay_window.configure(bg=TRANSPARENT_COLOR)
    overlay_window.attributes("-transparentcolor", TRANSPARENT_COLOR)

    x, y, w, h = region_x.get(), region_y.get(), region_w.get(), region_h.get()
    overlay_window.geometry(f"{w}x{h}+{x}+{y}")

    canvas = tk.Canvas(overlay_window, width=w, height=h, bg=TRANSPARENT_COLOR, highlightthickness=0)
    canvas.pack()
    canvas.create_rectangle(1, 1, w-2, h-2, outline="red", width=3)

def hide_region_overlay():
    global overlay_window
    if overlay_window:
        overlay_window.destroy()
        overlay_window = None

# -----------------------------
# START/STOP FISHING
# -----------------------------

def toggle_fishing():
    global stop_timer_id

    # Stop fishing - check if bot is actually running
    if fishing.running:
        fishing.stop_bot()
        # Wait a moment for the thread to respond
        root.after(100, lambda: update_ui_after_stop())
        return

    # Start fishing
    try:
        fishing.start_bot()
        start_button.config(text="Stop Fishing")
        status_label.config(text="Fishing started")

        minutes = run_time_minutes.get()
        if minutes > 0:
            # Use a named function to avoid lambda closure issues
            def auto_stop():
                toggle_fishing()
            stop_timer_id = root.after(minutes*60*1000, auto_stop)
    except FileNotFoundError:
        status_label.config(text="Error: fishing.py not found")
    except Exception as e:
        status_label.config(text=f"Error starting fishing: {e}")

def update_ui_after_stop():
    """Update UI after stopping fishing bot."""
    global stop_timer_id
    # Check if bot is actually stopped (with retry limit)
    max_retries = 10
    retry_count = getattr(update_ui_after_stop, '_retry_count', 0)
    
    if fishing.running and retry_count < max_retries:
        # If still running, wait a bit more and check again
        update_ui_after_stop._retry_count = retry_count + 1
        root.after(200, update_ui_after_stop)
        return
    
    # Reset retry counter
    update_ui_after_stop._retry_count = 0
    
    start_button.config(text="Start Fishing")
    status_label.config(text="Fishing stopped")
    if stop_timer_id:
        root.after_cancel(stop_timer_id)
        stop_timer_id = None
    # Hide any bite overlay
    if bite_overlay_window:
        hide_bite_overlay()

# -----------------------------
# UI SETUP
# -----------------------------

root = tk.Tk()
root.title("Let's Fish!")
root.geometry("500x400")

# Variables
region_x = tk.IntVar(value=config.REGION[0])
region_y = tk.IntVar(value=config.REGION[1])
region_w = tk.IntVar(value=config.REGION[2])
region_h = tk.IntVar(value=config.REGION[3])
run_time_minutes = tk.IntVar(value=config.RUN_TIME_MINUTES)
bobber_confidence = tk.DoubleVar(value=config.BOBBER_CONFIDENCE)
movement_threshold = tk.IntVar(value=config.MOVEMENT_THRESHOLD)
image_brightness = tk.IntVar(value=config.IMAGE_BRIGHTNESS)
image_contrast = tk.IntVar(value=config.IMAGE_CONTRAST)
image_blur = tk.IntVar(value=config.IMAGE_BLUR)
image_sharpen = tk.BooleanVar(value=config.IMAGE_SHARPEN)
image_gamma = tk.DoubleVar(value=config.IMAGE_GAMMA)

# Labels/Entries
ttk.Label(root, text="Fishing Area").pack(pady=5)
frame = ttk.Frame(root)
frame.pack()
ttk.Label(frame, text="X").grid(row=0, column=0)
ttk.Entry(frame, textvariable=region_x, width=6).grid(row=0, column=1)
ttk.Label(frame, text="Y").grid(row=0, column=2)
ttk.Entry(frame, textvariable=region_y, width=6).grid(row=0, column=3)
ttk.Label(frame, text="W").grid(row=1, column=0)
ttk.Entry(frame, textvariable=region_w, width=6).grid(row=1, column=1)
ttk.Label(frame, text="H").grid(row=1, column=2)
ttk.Entry(frame, textvariable=region_h, width=6).grid(row=1, column=3)

# Buttons
ttk.Button(root, text="Set Fishing Area", command=set_region_click).pack(pady=6)
ttk.Button(root, text="Show/Hide Fishing Area", command=show_region_overlay).pack(pady=4)
start_button = ttk.Button(root, text="Start Fishing", command=toggle_fishing)
start_button.pack(pady=6)

# Advanced Settings
ttk.Separator(root, orient='horizontal').pack(fill='x', pady=10)
ttk.Label(root, text="Advanced Settings").pack(pady=5)

settings_frame = ttk.Frame(root)
settings_frame.pack(pady=5)

ttk.Label(settings_frame, text="Run Time (minutes, 0 = infinite)").grid(row=0, column=0, padx=5, sticky='e')
ttk.Entry(settings_frame, textvariable=run_time_minutes, width=10).grid(row=0, column=1, padx=5)

ttk.Label(settings_frame, text="Max Bobber Confidence (0.0-1.0):").grid(row=1, column=0, padx=5, sticky='e')
ttk.Entry(settings_frame, textvariable=bobber_confidence, width=10).grid(row=1, column=1, padx=5)
#ttk.Label(settings_frame, text="(Will try: max, max-0.03, max-0.06, max-0.09)", font=('TkDefaultFont', 8)).grid(row=0, column=2, padx=5, sticky='w')

ttk.Label(settings_frame, text="Movement Threshold:").grid(row=2, column=0, padx=5, sticky='e')
ttk.Entry(settings_frame, textvariable=movement_threshold, width=10).grid(row=2, column=1, padx=5)

# Image Adjustment Settings
# ttk.Separator(root, orient='horizontal').pack(fill='x', pady=10)
# ttk.Label(root, text="Image Adjustments").pack(pady=5)

# img_frame = ttk.Frame(root)
# img_frame.pack(pady=5)

# ttk.Label(img_frame, text="Brightness (-100 to 100):").grid(row=0, column=0, padx=5, sticky='e')
# ttk.Entry(img_frame, textvariable=image_brightness, width=10).grid(row=0, column=1, padx=5)

# ttk.Label(img_frame, text="Contrast (-100 to 100):").grid(row=1, column=0, padx=5, sticky='e')
# ttk.Entry(img_frame, textvariable=image_contrast, width=10).grid(row=1, column=1, padx=5)

# ttk.Label(img_frame, text="Blur (0-10):").grid(row=2, column=0, padx=5, sticky='e')
# ttk.Entry(img_frame, textvariable=image_blur, width=10).grid(row=2, column=1, padx=5)

# ttk.Label(img_frame, text="Gamma (0.1-3.0):").grid(row=3, column=0, padx=5, sticky='e')
# ttk.Entry(img_frame, textvariable=image_gamma, width=10).grid(row=3, column=1, padx=5)

# ttk.Label(img_frame, text="Sharpen:").grid(row=4, column=0, padx=5, sticky='e')
# ttk.Checkbutton(img_frame, variable=image_sharpen).grid(row=4, column=1, padx=5, sticky='w')

ttk.Button(root, text="Save Settings", command=save_settings_to_config).pack(pady=6, padx=10, anchor="e", fill="x")

# Status labels
status_label = ttk.Label(root, text="Ready")
status_label.pack(pady=5)
timer_label = ttk.Label(root, text="Time left: 0:00")
timer_label.pack(pady=2)

# -----------------------------
# Live timer callback
# -----------------------------

def update_timer(seconds_left):
    minutes = seconds_left // 60
    seconds = seconds_left % 60
    timer_label.config(text=f"Time left: {minutes}:{seconds:02}")

fishing.set_timer_callback(update_timer)

# -----------------------------
# Bite overlay callback (runs on main thread)
# -----------------------------

def create_bite_overlay(x, y, w, h):
    """Create bite overlay on main UI thread. Called from fishing bot."""
    global bite_overlay_window
    
    # Remove existing overlay if any
    if bite_overlay_window:
        try:
            bite_overlay_window.destroy()
        except:
            pass
        bite_overlay_window = None
    
    try:
        bite_overlay_window = tk.Toplevel(root)
        bite_overlay_window.overrideredirect(True)
        bite_overlay_window.attributes("-topmost", True)
        
        TRANSPARENT_COLOR = "magenta"
        bite_overlay_window.configure(bg=TRANSPARENT_COLOR)
        bite_overlay_window.attributes("-transparentcolor", TRANSPARENT_COLOR)
        
        left = int(x - w // 2)
        top = int(y - h // 2)
        bite_overlay_window.geometry(f"{w}x{h}+{left}+{top}")
        
        canvas = tk.Canvas(
            bite_overlay_window,
            width=w,
            height=h,
            bg=TRANSPARENT_COLOR,
            highlightthickness=0
        )
        canvas.pack()
        
        # Draw green rectangle
        canvas.create_rectangle(
            1, 1, w-2, h-2,
            outline="green",
            width=3
        )
        
        # Schedule periodic updates to keep window visible
        def update_overlay():
            if bite_overlay_window:
                try:
                    bite_overlay_window.update_idletasks()
                    root.after(100, update_overlay)  # Update every 100ms
                except:
                    pass
        
        update_overlay()
        return bite_overlay_window
    except Exception as e:
        print(f"Error creating bite overlay: {e}")
        return None

def hide_bite_overlay():
    """Hide bite overlay. Called from fishing bot."""
    global bite_overlay_window
    if bite_overlay_window:
        try:
            bite_overlay_window.destroy()
        except:
            pass
        bite_overlay_window = None

# Register the overlay callbacks
fishing.set_overlay_callback(create_bite_overlay)
fishing.set_hide_overlay_callback(hide_bite_overlay)

root.mainloop()