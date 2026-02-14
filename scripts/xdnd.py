#!/usr/bin/env python3
"""XDND (X Drag and Drop) v5 protocol implementation via ctypes.

Simulates dragging a file from a file manager to a target window.
Works reliably with Qt apps (WeChat) that ignore X11 SendEvent for input.
"""
import ctypes, ctypes.util, os, time

libX11 = ctypes.cdll.LoadLibrary(ctypes.util.find_library('X11'))

# Function signatures
libX11.XOpenDisplay.restype = ctypes.c_void_p
libX11.XOpenDisplay.argtypes = [ctypes.c_char_p]
libX11.XInternAtom.restype = ctypes.c_ulong
libX11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
libX11.XSetSelectionOwner.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
libX11.XGetSelectionOwner.restype = ctypes.c_ulong
libX11.XGetSelectionOwner.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
libX11.XCreateSimpleWindow.restype = ctypes.c_ulong
libX11.XCreateSimpleWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_ulong]
libX11.XDefaultRootWindow.restype = ctypes.c_ulong
libX11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
libX11.XFlush.argtypes = [ctypes.c_void_p]
libX11.XSelectInput.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_long]
libX11.XPending.restype = ctypes.c_int
libX11.XPending.argtypes = [ctypes.c_void_p]
libX11.XMapWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
libX11.XDestroyWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
libX11.XChangeProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
libX11.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]
libX11.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

# XEvent structures
class XClientMessageEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5)]

class XSelectionRequestEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("owner", ctypes.c_ulong), ("requestor", ctypes.c_ulong),
                ("selection", ctypes.c_ulong), ("target", ctypes.c_ulong), ("property", ctypes.c_ulong),
                ("time", ctypes.c_ulong)]

class XSelectionEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("requestor", ctypes.c_ulong), ("selection", ctypes.c_ulong),
                ("target", ctypes.c_ulong), ("property", ctypes.c_ulong), ("time", ctypes.c_ulong)]

class XEvent(ctypes.Union):
    _fields_ = [("type", ctypes.c_int), ("xclient", XClientMessageEvent),
                ("xselectionrequest", XSelectionRequestEvent), ("xselection", XSelectionEvent),
                ("pad", ctypes.c_long * 24)]

# Constants
ClientMessage = 33
SelectionRequest = 30
SelectionNotify = 31
PropModeReplace = 0
XA_ATOM = 4


def xdnd_send(target_wid, file_path, drop_x, drop_y, timeout=10):
    """Send a file to a window via XDND v5 drag-and-drop protocol.

    Args:
        target_wid: X11 window ID of the target window (int)
        file_path: Path to the file to send (str)
        drop_x, drop_y: Absolute screen coordinates for the drop point
        timeout: Max seconds to wait for SelectionRequest responses

    Returns:
        True if XDND handshake completed (SelectionRequest handled)
    """
    abs_path = os.path.abspath(file_path)
    if not os.path.exists(abs_path):
        print(f"ERROR: File not found: {abs_path}")
        return False

    file_uri = f'file://{abs_path}\r\n'.encode()

    dpy = libX11.XOpenDisplay(None)
    if not dpy:
        print("ERROR: Cannot open X display")
        return False

    root = libX11.XDefaultRootWindow(dpy)

    def atom(name):
        return libX11.XInternAtom(dpy, name.encode(), 0)

    XdndAware = atom('XdndAware')
    XdndEnter = atom('XdndEnter')
    XdndPosition = atom('XdndPosition')
    XdndDrop = atom('XdndDrop')
    XdndActionCopy = atom('XdndActionCopy')
    XdndSelection = atom('XdndSelection')
    text_uri_list = atom('text/uri-list')

    # Create invisible source window
    src = libX11.XCreateSimpleWindow(dpy, root, 0, 0, 1, 1, 0, 0, 0)
    libX11.XSelectInput(dpy, src, 0xFFFFFF)
    libX11.XMapWindow(dpy, src)

    # Set XdndAware v5
    version = (ctypes.c_long * 1)(5)
    libX11.XChangeProperty(dpy, src, XdndAware, XA_ATOM, 32, PropModeReplace,
                           ctypes.cast(version, ctypes.c_char_p), 1)

    # Become selection owner
    libX11.XSetSelectionOwner(dpy, XdndSelection, src, 0)
    if libX11.XGetSelectionOwner(dpy, XdndSelection) != src:
        print("ERROR: Failed to acquire XdndSelection")
        libX11.XDestroyWindow(dpy, src)
        return False

    target = target_wid

    # Step 1: XdndEnter
    ev = XEvent()
    ev.xclient.type = ClientMessage
    ev.xclient.window = target
    ev.xclient.message_type = XdndEnter
    ev.xclient.format = 32
    ev.xclient.data[0] = src
    ev.xclient.data[1] = (5 << 24)  # version 5, <=3 types
    ev.xclient.data[2] = text_uri_list
    ev.xclient.data[3] = 0
    ev.xclient.data[4] = 0
    libX11.XSendEvent(dpy, target, 0, 0, ctypes.byref(ev))
    libX11.XFlush(dpy)
    time.sleep(0.1)

    # Step 2: XdndPosition
    ev2 = XEvent()
    ev2.xclient.type = ClientMessage
    ev2.xclient.window = target
    ev2.xclient.message_type = XdndPosition
    ev2.xclient.format = 32
    ev2.xclient.data[0] = src
    ev2.xclient.data[1] = 0
    ev2.xclient.data[2] = (drop_x << 16) | drop_y
    ev2.xclient.data[3] = 0
    ev2.xclient.data[4] = XdndActionCopy
    libX11.XSendEvent(dpy, target, 0, 0, ctypes.byref(ev2))
    libX11.XFlush(dpy)
    time.sleep(0.5)

    # Step 3: XdndDrop
    ev3 = XEvent()
    ev3.xclient.type = ClientMessage
    ev3.xclient.window = target
    ev3.xclient.message_type = XdndDrop
    ev3.xclient.format = 32
    ev3.xclient.data[0] = src
    ev3.xclient.data[1] = 0
    ev3.xclient.data[2] = 0
    libX11.XSendEvent(dpy, target, 0, 0, ctypes.byref(ev3))
    libX11.XFlush(dpy)

    # Step 4: Handle SelectionRequest events
    handled = False
    deadline = time.time() + timeout
    while time.time() < deadline:
        while libX11.XPending(dpy):
            xev = XEvent()
            libX11.XNextEvent(dpy, ctypes.byref(xev))
            if xev.type == SelectionRequest:
                sr = xev.xselectionrequest
                libX11.XChangeProperty(dpy, sr.requestor, sr.property, text_uri_list,
                                       8, PropModeReplace, file_uri, len(file_uri))
                notify = XEvent()
                notify.xselection.type = SelectionNotify
                notify.xselection.requestor = sr.requestor
                notify.xselection.selection = sr.selection
                notify.xselection.target = sr.target
                notify.xselection.property = sr.property
                notify.xselection.time = sr.time
                libX11.XSendEvent(dpy, sr.requestor, 0, 0, ctypes.byref(notify))
                libX11.XFlush(dpy)
                handled = True
        time.sleep(0.1)

    # Cleanup
    libX11.XDestroyWindow(dpy, src)
    libX11.XFlush(dpy)
    return handled
