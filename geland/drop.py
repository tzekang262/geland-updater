"""Optional Windows shell file drop; does not execute dropped files."""
import os


def enable_drop(root, receive):
    if os.name != "nt":
        return None
    import ctypes as c
    from ctypes import wintypes as w
    user32, shell32 = c.windll.user32, c.windll.shell32
    callback_type = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
    user32.GetAncestor.argtypes = [w.HWND, w.UINT]; user32.GetAncestor.restype = w.HWND
    user32.SetWindowLongPtrW.argtypes = [w.HWND, c.c_int, c.c_void_p]; user32.SetWindowLongPtrW.restype = c.c_void_p
    user32.CallWindowProcW.argtypes = [c.c_void_p, w.HWND, w.UINT, w.WPARAM, w.LPARAM]; user32.CallWindowProcW.restype = c.c_ssize_t
    shell32.DragAcceptFiles.argtypes = [w.HWND, w.BOOL]
    shell32.DragQueryFileW.argtypes = [w.HANDLE, w.UINT, w.LPWSTR, w.UINT]; shell32.DragQueryFileW.restype = w.UINT
    shell32.DragFinish.argtypes = [w.HANDLE]
    root.update_idletasks()
    hwnd = user32.GetAncestor(root.winfo_id(), 2)
    old_proc = None
    def procedure(window, message, wp, lp):
        if message == 0x233:
            try:
                count = shell32.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)
                paths = []
                for i in range(min(count, 10)):
                    length = shell32.DragQueryFileW(wp, i, None, 0)
                    buf = c.create_unicode_buffer(length + 1)
                    shell32.DragQueryFileW(wp, i, buf, length + 1)
                    paths.append(buf.value)
                root.after_idle(lambda: receive(paths))
            finally:
                shell32.DragFinish(wp)
            return 0
        return user32.CallWindowProcW(old_proc, window, message, wp, lp)
    callback = callback_type(procedure)
    old_proc = user32.SetWindowLongPtrW(hwnd, -4, c.cast(callback, c.c_void_p))
    if not old_proc:
        raise OSError("無法啟用 Windows 檔案拖放")
    shell32.DragAcceptFiles(hwnd, True)
    return callback, old_proc, hwnd
