"""
Test 2: Template Matching Kontrolü

KULLANIM:
1. Chrome'u aç, Amazon'da herhangi bir keyword ara
2. Bu scripti çalıştır
3. H10 ikonunu bulabildi mi kontrol et

Xray açıkken şunu da çalıştır:
- export_button.png eşleşiyor mu?
"""

import ctypes
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import pyautogui
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = str(BASE_DIR / "templates")

screen_w, screen_h = pyautogui.size()
print(f"Ekran: {screen_w}x{screen_h}")
print(f"Template dizini: {TEMPLATES_DIR}\n")

templates_to_test = [
    ("h10_icon.png",        "Helium 10 toolbar ikonu"),
    ("xray_menu_item.png",  "Xray menü öğesi (H10 popup açıkken)"),
    ("export_button.png",   "Export butonu (Xray açıkken)"),
    ("csv_option.png",      "CSV seçeneği (Export dropdown açıkken)"),
]

for filename, description in templates_to_test:
    path = os.path.join(TEMPLATES_DIR, filename)
    if not os.path.exists(path):
        print(f"[EKSIK]  {filename} — dosya yok")
        continue

    print(f"Test: {description} ({filename})")
    found = False
    for confidence in [0.9, 0.8, 0.7, 0.6]:
        try:
            location = pyautogui.locateOnScreen(path, confidence=confidence)
            if location:
                center = pyautogui.center(location)
                print(f"  [BULUNDU] confidence={confidence} → ({center.x}, {center.y})")
                found = True
                break
        except pyautogui.ImageNotFoundException:
            pass
        except Exception as e:
            print(f"  [HATA] confidence={confidence}: {e}")
            break

    if not found:
        print(f"  [BULUNAMADI] Hiçbir confidence seviyesinde eşleşmedi (0.9→0.6)")
        print(f"  → Template'i yeniden kes, daha geniş veya daha dar crop dene")

    print()
