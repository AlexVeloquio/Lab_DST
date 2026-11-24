"""Windows Classic Bluetooth inquiry. Does not pair or open serial ports."""
import ctypes as c
from ctypes import wintypes as w
import json, sys
from datetime import datetime, timezone
class ST(c.Structure):
    _fields_=[(str(n),w.WORD) for n in range(8)]
class Info(c.Structure):
    _fields_=[('size',w.DWORD),('addr',c.c_ulonglong),('cls',w.ULONG),('connected',w.BOOL),('remembered',w.BOOL),('paired',w.BOOL),('seen',ST),('used',ST),('name',w.WCHAR*248)]
class Search(c.Structure):
    _fields_=[('size',w.DWORD),('a',w.BOOL),('r',w.BOOL),('u',w.BOOL),('c',w.BOOL),('inquiry',w.BOOL),('timeout',c.c_ubyte),('radio',w.HANDLE)]
b=c.WinDLL('BluetoothAPIs.dll',use_last_error=True)
b.BluetoothFindFirstDevice.restype=w.HANDLE
b.BluetoothFindFirstDevice.argtypes=[c.POINTER(Search),c.POINTER(Info)]
b.BluetoothFindNextDevice.argtypes=[w.HANDLE,c.POINTER(Info)]
b.BluetoothFindDeviceClose.argtypes=[w.HANDLE]
s=Search();s.size=c.sizeof(s);s.a=s.r=s.u=s.c=s.inquiry=1;s.timeout=6
i=Info();i.size=c.sizeof(i)
h=b.BluetoothFindFirstDevice(c.byref(s),c.byref(i));devices=[]
if h:
    try:
        while True:
            values=[getattr(i.seen,str(n)) for n in range(8)]
            seen=None
            if values[0]:
                seen=datetime(values[0],values[1],values[3],values[4],values[5],values[6],tzinfo=timezone.utc).isoformat()
            devices.append(dict(device_class=hex(i.cls),name=i.name or '(sin nombre)',mac=':'.join(f'{(i.addr>>shift)&255:02X}' for shift in range(40,-1,-8)),connected=bool(i.connected),paired=bool(i.paired),remembered=bool(i.remembered),seen_utc=seen))
            i=Info();i.size=c.sizeof(i)
            if not b.BluetoothFindNextDevice(h,c.byref(i)):break
    finally:b.BluetoothFindDeviceClose(h)
print(json.dumps(dict(scan_utc=datetime.now(timezone.utc).isoformat(),devices=devices),ensure_ascii=True,indent=2))
