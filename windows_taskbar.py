"""Windows Shell identity and icons for the portable Moisten executable."""
import ctypes
from ctypes import wintypes
import os
import sys

APP_ID = "Signxer.Moisten.Desktop"


def _properties(icon_path):
    from win32com.propsys import pscon
    # Apply the ID last. Explorer can immediately resolve the group's icon then.
    return (
        (pscon.PKEY_AppUserModel_RelaunchCommand, f'"{sys.executable}"'),
        (pscon.PKEY_AppUserModel_RelaunchDisplayNameResource, "润物 Moisten"),
        (pscon.PKEY_AppUserModel_RelaunchIconResource, os.path.abspath(icon_path) + ",0"),
        (pscon.PKEY_AppUserModel_ID, APP_ID),
    )


def _class_icons(hwnd, *, verify=False):
    """Use the EXE's shared icon handles for the Qt window class fallback."""
    import win32api
    module = win32api.GetModuleHandle(None)
    group = win32api.EnumResourceNames(module, 14)[0]  # RT_GROUP_ICON
    user = ctypes.WinDLL("user32", use_last_error=True)
    load = user.LoadImageW
    load.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p, wintypes.UINT,
                     ctypes.c_int, ctypes.c_int, wintypes.UINT]
    load.restype = wintypes.HANDLE
    set_icon = user.SetClassLongPtrW
    set_icon.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    set_icon.restype = ctypes.c_size_t
    get_icon = user.GetClassLongPtrW
    get_icon.argtypes = [wintypes.HWND, ctypes.c_int]
    get_icon.restype = ctypes.c_size_t
    for index, metric in ((-14, 11), (-34, 49)):  # GCLP_HICON, GCLP_HICONSM
        size = user.GetSystemMetrics(metric)
        icon = load(module, group, 1, size, size, 0x8000)  # IMAGE_ICON | LR_SHARED
        if not icon:
            raise ctypes.WinError(ctypes.get_last_error())
        if not verify:
            set_icon(hwnd, index, icon)
        if get_icon(hwnd, index) != icon:
            raise RuntimeError(f"Windows class icon unavailable ({index})")


def configure(hwnd, icon_path, log):
    from win32com.propsys import propsys
    import pythoncom

    store = propsys.SHGetPropertyStoreForWindow(hwnd)
    values = _properties(icon_path)
    for key, value in values:
        store.SetValue(key, propsys.PROPVARIANTType(value, pythoncom.VT_LPWSTR))
    store.Commit()
    try:
        _class_icons(hwnd)
    except Exception as exc:
        log(f"Windows 窗口类图标设置失败: {exc}")

    def clear():
        try:
            for key, _ in reversed(values):
                store.SetValue(key, propsys.PROPVARIANTType(None, pythoncom.VT_EMPTY))
            store.Commit()
        except Exception as exc:
            log(f"释放 Windows 任务栏属性失败: {exc}")

    return clear


def verify(hwnd, icon_path):
    """Read back the Shell properties after startup and resolve the icon via Win32."""
    from win32com.propsys import propsys
    import win32gui
    store = propsys.SHGetPropertyStoreForWindow(hwnd)
    for key, expected in _properties(icon_path):
        if store.GetValue(key).GetValue() != expected:
            raise RuntimeError(f"Windows taskbar property mismatch ({key})")
    large, small = win32gui.ExtractIconEx(icon_path, 0)
    try:
        if not large or not small or not all(large + small):
            raise RuntimeError("Windows could not extract the taskbar icons")
    finally:
        for handle in large + small:
            if handle:
                win32gui.DestroyIcon(handle)
    _class_icons(hwnd, verify=True)
