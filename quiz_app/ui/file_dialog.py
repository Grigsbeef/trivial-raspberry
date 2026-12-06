"""
A native "open file" dialog via tkinter (ships with Python on Windows and
most desktops; on a Raspberry Pi it needs `sudo apt install python3-tk`).
"""

_unavailable = False


def choose_file(title, filetypes):
    """Path picked in the dialog, "" if the user cancelled, or None if no
    dialog can be shown on this machine (callers then tell the user to drag
    a file onto the window instead)."""
    global _unavailable
    if _unavailable:
        return None
    try:
        import tkinter
        from tkinter import filedialog
    except Exception:
        _unavailable = True
        return None
    try:
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            return filedialog.askopenfilename(title=title, filetypes=filetypes) or ""
        finally:
            root.destroy()
    except Exception:
        _unavailable = True
        return None
