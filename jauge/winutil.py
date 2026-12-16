"""Petits appels Windows pour la fenêtre."""
import ctypes


def style_titlebar(hwnd, caption_rgb=(0x14, 0x14, 0x14), text_rgb=(0xEC, 0xEC, 0xEC)):
    """Barre de titre sombre, couleur unie (Windows 11)."""
    try:
        dwm = ctypes.windll.dwmapi
        dark = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), 4)
        for attr, rgb in ((35, caption_rgb), (34, caption_rgb), (36, text_rgb)):
            c = ctypes.c_int(rgb[0] | (rgb[1] << 8) | (rgb[2] << 16))
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(c), 4)
    except Exception:
        pass
