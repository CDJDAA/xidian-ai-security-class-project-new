"""Launch a fixed GUI command on Windows' interactive Default desktop.

Python subprocess.STARTUPINFO does not forward an lpDesktop attribute, so this
small adapter uses CreateProcessW and retains only the process handle for poll().
"""
import ctypes
from ctypes import wintypes as w
import msvcrt
import os
import subprocess


class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', w.DWORD), ('lpReserved', w.LPWSTR), ('lpDesktop', w.LPWSTR),
        ('lpTitle', w.LPWSTR), ('dwX', w.DWORD), ('dwY', w.DWORD),
        ('dwXSize', w.DWORD), ('dwYSize', w.DWORD), ('dwXCountChars', w.DWORD),
        ('dwYCountChars', w.DWORD), ('dwFillAttribute', w.DWORD),
        ('dwFlags', w.DWORD), ('wShowWindow', w.WORD), ('cbReserved2', w.WORD),
        ('lpReserved2', ctypes.POINTER(ctypes.c_byte)), ('hStdInput', w.HANDLE),
        ('hStdOutput', w.HANDLE), ('hStdError', w.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', w.HANDLE), ('hThread', w.HANDLE),
        ('dwProcessId', w.DWORD), ('dwThreadId', w.DWORD)]


class DesktopProcess:
    def __init__(self, handle, pid, kernel):
        self.handle, self.pid, self.kernel = handle, pid, kernel
        self.returncode = None

    def poll(self):
        if self.returncode is None:
            code = w.DWORD()
            if not self.kernel.GetExitCodeProcess(self.handle, ctypes.byref(code)):
                raise ctypes.WinError(ctypes.get_last_error())
            if code.value != 259:  # STILL_ACTIVE
                self.returncode = code.value
                self.kernel.CloseHandle(self.handle)
                self.handle = None
        return self.returncode

    def __del__(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)


def launch(args, cwd, env, log):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, ctypes.c_void_p,
        ctypes.c_void_p, w.BOOL, w.DWORD, ctypes.c_void_p, w.LPCWSTR,
        ctypes.POINTER(STARTUPINFO), ctypes.POINTER(PROCESS_INFORMATION)]
    kernel.CreateProcessW.restype = w.BOOL
    kernel.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    command = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
    environment = ctypes.create_unicode_buffer('\0'.join(f'{k}={v}' for k, v in sorted(env.items(), key=lambda item: item[0].upper())) + '\0\0')
    startup = STARTUPINFO()
    startup.cb = ctypes.sizeof(startup)
    startup.lpDesktop = r'WinSta0\Default'
    startup.dwFlags = 0x100  # STARTF_USESTDHANDLES; no console window
    info = PROCESS_INFORMATION()
    with open(os.devnull, 'rb') as source:
        descriptors = [source.fileno(), log.fileno()]
        previous = [os.get_inheritable(fd) for fd in descriptors]
        try:
            for fd in descriptors:
                os.set_inheritable(fd, True)
            startup.hStdInput = msvcrt.get_osfhandle(source.fileno())
            startup.hStdOutput = startup.hStdError = msvcrt.get_osfhandle(log.fileno())
            if not kernel.CreateProcessW(args[0], command, None, None, True,
                    0x08000000 | 0x400, environment, str(cwd), ctypes.byref(startup), ctypes.byref(info)):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            for fd, value in zip(descriptors, previous):
                os.set_inheritable(fd, value)
    kernel.CloseHandle(info.hThread)
    return DesktopProcess(info.hProcess, info.dwProcessId, kernel)
