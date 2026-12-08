"""Lists Windows audio sessions (who is playing or recording sound) through WASAPI.

Written against the raw COM interfaces with ctypes so the project keeps no
third-party dependency. Only the methods used here are declared; the numbers
are each method's position in its interface's vtable.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

RENDER, CAPTURE = 0, 1
_FLOW_NAMES = {RENDER: "render", CAPTURE: "capture"}
_DEVICE_STATE_ACTIVE = 0x1
_SESSION_STATE_ACTIVE = 1
_CLSCTX_ALL = 0x17
_COINIT_APARTMENTTHREADED = 0x2
_RPC_E_CHANGED_MODE = 0x80010106


class _Guid(ctypes.Structure):
    _fields_ = [
        ("data1", wintypes.DWORD),
        ("data2", wintypes.WORD),
        ("data3", wintypes.WORD),
        ("data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def parse(cls, text: str) -> _Guid:
        guid = cls()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p("{" + text + "}"), ctypes.byref(guid))
        return guid


_CLSID_DEVICE_ENUMERATOR = "BCDE0395-E52F-467C-8E3D-C4579291692E"
_IID_DEVICE_ENUMERATOR = "A95664D2-9614-4F35-A746-DE8DB63617E6"
_IID_SESSION_MANAGER2 = "77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"
_IID_SESSION_CONTROL2 = "BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"

# vtable positions
_QUERY_INTERFACE, _RELEASE = 0, 2
_ENUM_AUDIO_ENDPOINTS = 3  # IMMDeviceEnumerator
_COLLECTION_COUNT, _COLLECTION_ITEM = 3, 4  # IMMDeviceCollection
_DEVICE_ACTIVATE = 3  # IMMDevice
_GET_SESSION_ENUMERATOR = 5  # IAudioSessionManager2
_SESSIONS_COUNT, _SESSIONS_ITEM = 3, 4  # IAudioSessionEnumerator
_SESSION_STATE = 3  # IAudioSessionControl
_SESSION_PROCESS_ID = 14  # IAudioSessionControl2


@dataclass(frozen=True)
class AudioSession:
    """One app's audio stream on one device."""

    process_name: str
    process_id: int
    flow: str
    active: bool


def _call(pointer: ctypes.c_void_p, index: int, *args, argtypes=()) -> None:
    """Invoke method ``index`` of a COM object; raises OSError on failure."""
    vtable = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)
    prototype(vtable[index])(pointer, *args)


def _release(pointer: ctypes.c_void_p) -> None:
    if pointer:
        vtable = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(vtable[_RELEASE])(pointer)


def _out_pointer(pointer: ctypes.c_void_p, index: int, *args, argtypes=()) -> ctypes.c_void_p:
    result = ctypes.c_void_p()
    _call(pointer, index, *args, ctypes.byref(result), argtypes=(*argtypes, ctypes.POINTER(ctypes.c_void_p)))
    return result


def _out_number(pointer: ctypes.c_void_p, index: int, ctype) -> int:
    value = ctype()
    _call(pointer, index, ctypes.byref(value), argtypes=(ctypes.POINTER(ctype),))
    return value.value


def list_audio_sessions(process_name_of) -> list[AudioSession]:
    """Every audio session on every active playback and recording device.

    ``process_name_of`` maps a process id to its executable name.
    """
    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx.restype = ctypes.c_long
    initialized = ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
    owns_com = initialized >= 0
    if not owns_com and initialized & 0xFFFFFFFF != _RPC_E_CHANGED_MODE:
        raise OSError(f"COM initialization failed: {initialized & 0xFFFFFFFF:#x}")
    try:
        return _collect(process_name_of)
    finally:
        if owns_com:
            ole32.CoUninitialize()


def _collect(process_name_of) -> list[AudioSession]:
    enumerator = ctypes.c_void_p()
    ctypes.oledll.ole32.CoCreateInstance(
        ctypes.byref(_Guid.parse(_CLSID_DEVICE_ENUMERATOR)),
        None,
        _CLSCTX_ALL,
        ctypes.byref(_Guid.parse(_IID_DEVICE_ENUMERATOR)),
        ctypes.byref(enumerator),
    )
    found: list[AudioSession] = []
    try:
        for flow in (RENDER, CAPTURE):
            devices = _out_pointer(
                enumerator, _ENUM_AUDIO_ENDPOINTS, flow, _DEVICE_STATE_ACTIVE, argtypes=(ctypes.c_int, wintypes.DWORD)
            )
            try:
                for index in range(_out_number(devices, _COLLECTION_COUNT, wintypes.UINT)):
                    device = _out_pointer(devices, _COLLECTION_ITEM, index, argtypes=(wintypes.UINT,))
                    try:
                        found.extend(_device_sessions(device, flow, process_name_of))
                    finally:
                        _release(device)
            finally:
                _release(devices)
    finally:
        _release(enumerator)
    return found


def _device_sessions(device: ctypes.c_void_p, flow: int, process_name_of) -> list[AudioSession]:
    manager = _out_pointer(
        device,
        _DEVICE_ACTIVATE,
        ctypes.byref(_Guid.parse(_IID_SESSION_MANAGER2)),
        _CLSCTX_ALL,
        None,
        argtypes=(ctypes.POINTER(_Guid), wintypes.DWORD, ctypes.c_void_p),
    )
    try:
        sessions = _out_pointer(manager, _GET_SESSION_ENUMERATOR)
        try:
            count = _out_number(sessions, _SESSIONS_COUNT, ctypes.c_int)
            return [_read_session(sessions, index, flow, process_name_of) for index in range(count)]
        finally:
            _release(sessions)
    finally:
        _release(manager)


def _read_session(sessions: ctypes.c_void_p, index: int, flow: int, process_name_of) -> AudioSession:
    control = _out_pointer(sessions, _SESSIONS_ITEM, index, argtypes=(ctypes.c_int,))
    try:
        control2 = _out_pointer(
            control,
            _QUERY_INTERFACE,
            ctypes.byref(_Guid.parse(_IID_SESSION_CONTROL2)),
            argtypes=(ctypes.POINTER(_Guid),),
        )
        try:
            state = _out_number(control2, _SESSION_STATE, ctypes.c_int)
            process_id = _session_process_id(control2)
        finally:
            _release(control2)
    finally:
        _release(control)
    return AudioSession(
        process_name=process_name_of(process_id) if process_id else "",
        process_id=process_id,
        flow=_FLOW_NAMES[flow],
        active=state == _SESSION_STATE_ACTIVE,
    )


def _session_process_id(control2: ctypes.c_void_p) -> int:
    try:
        return _out_number(control2, _SESSION_PROCESS_ID, wintypes.DWORD)
    except OSError:
        return 0  # the system sounds session has no single owner
