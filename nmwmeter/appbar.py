"""把視窗固定在螢幕上方（Windows 的 AppBar，和工作列同一種機制）。
其他視窗最大化時，頂端會停在這條之下；非 Windows 系統不做任何事。"""

import sys

_registered = set()

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class APPBARDATA(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND),
                    ("uCallbackMessage", wintypes.UINT), ("uEdge", wintypes.UINT),
                    ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]

    _shell32 = ctypes.windll.shell32
    _shell32.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(APPBARDATA)]
    _shell32.SHAppBarMessage.restype = ctypes.c_size_t
    ABM_NEW, ABM_REMOVE, ABM_QUERYPOS, ABM_SETPOS = 0, 1, 2, 3
    ABE_TOP = 1

    def _data(hwnd):
        d = APPBARDATA()
        d.cbSize = ctypes.sizeof(APPBARDATA)
        d.hWnd = hwnd
        return d

    def dock_top(hwnd, left, top, width, height):
        """在螢幕上方保留 height 的空間。回傳實際 (left, top, right, bottom)（實體像素），失敗回傳 None。"""
        try:
            abd = _data(hwnd)
            if hwnd not in _registered:
                _shell32.SHAppBarMessage(ABM_NEW, ctypes.byref(abd))
                _registered.add(hwnd)
            abd.uEdge = ABE_TOP
            abd.rc = wintypes.RECT(left, top, left + width, top + height)
            _shell32.SHAppBarMessage(ABM_QUERYPOS, ctypes.byref(abd))
            abd.rc.bottom = abd.rc.top + height
            _shell32.SHAppBarMessage(ABM_SETPOS, ctypes.byref(abd))
            return abd.rc.left, abd.rc.top, abd.rc.right, abd.rc.bottom
        except Exception:
            return None

    def remove_all():
        for hwnd in list(_registered):
            try:
                _shell32.SHAppBarMessage(ABM_REMOVE, ctypes.byref(_data(hwnd)))
            except Exception:
                pass
            _registered.discard(hwnd)
else:
    def dock_top(hwnd, left, top, width, height):
        return None

    def remove_all():
        _registered.clear()
