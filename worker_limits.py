"""Disposable worker limits, fixed-message IPC and wall-time supervision.

A process boundary and memory limit are not a privilege/network sandbox.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import queue
import struct
import threading
import time

MAX_METADATA = 8 * 1024 * 1024
MAX_PAYLOAD = 32 * 1024 * 1024
_job_handle = None


class WorkerError(Exception):
    pass


def apply_memory_cap(limit):
    """Apply a verified per-process memory bound or fail closed."""
    if os.name == "nt":
        return _windows_memory_cap(limit)
    try:
        import resource
        hard = resource.getrlimit(resource.RLIMIT_AS)[1]
        cap = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
        current = resource.getrlimit(resource.RLIMIT_AS)[0]
        return 0 < current <= limit
    except (ImportError, OSError, ValueError, AttributeError):
        return False


def _windows_memory_cap(limit):
    # Windows 8+ supports nested jobs; a restrictive parent job may prohibit
    # association. In that case untrusted parsing must not proceed.
    global _job_handle
    try:
        import ctypes as c
        from ctypes import wintypes as w

        class Basic(c.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", c.c_longlong), ("PerJobUserTimeLimit", c.c_longlong),
                ("LimitFlags", w.DWORD), ("MinimumWorkingSetSize", c.c_size_t),
                ("MaximumWorkingSetSize", c.c_size_t), ("ActiveProcessLimit", w.DWORD),
                ("Affinity", c.c_size_t), ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD),
            ]

        class IOCounters(c.Structure):
            _fields_ = [(name, c.c_ulonglong) for name in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
            )]

        class Extended(c.Structure):
            _fields_ = [
                ("BasicLimitInformation", Basic), ("IoInfo", IOCounters),
                ("ProcessMemoryLimit", c.c_size_t), ("JobMemoryLimit", c.c_size_t),
                ("PeakProcessMemoryUsed", c.c_size_t), ("PeakJobMemoryUsed", c.c_size_t),
            ]

        k = c.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.argtypes = [c.c_void_p, w.LPCWSTR]
        k.CreateJobObjectW.restype = w.HANDLE
        k.GetCurrentProcess.argtypes = []
        k.GetCurrentProcess.restype = w.HANDLE
        k.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
        k.SetInformationJobObject.restype = w.BOOL
        k.QueryInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.c_void_p]
        k.QueryInformationJobObject.restype = w.BOOL
        k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        k.AssignProcessToJobObject.restype = w.BOOL
        k.IsProcessInJob.argtypes = [w.HANDLE, w.HANDLE, c.POINTER(w.BOOL)]
        k.IsProcessInJob.restype = w.BOOL
        k.CloseHandle.argtypes = [w.HANDLE]
        k.CloseHandle.restype = w.BOOL
        handle = k.CreateJobObjectW(None, None)
        if not handle:
            return False
        keep = False
        try:
            requested = Extended()
            requested.BasicLimitInformation.LimitFlags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
            requested.ProcessMemoryLimit = limit
            process = k.GetCurrentProcess()
            if not k.SetInformationJobObject(handle, 9, c.byref(requested), c.sizeof(requested)):
                return False
            if not k.AssignProcessToJobObject(handle, process):
                return False
            actual, member = Extended(), w.BOOL()
            if not k.QueryInformationJobObject(handle, 9, c.byref(actual), c.sizeof(actual), None):
                return False
            if not k.IsProcessInJob(process, handle, c.byref(member)):
                return False
            if not (member.value and actual.BasicLimitInformation.LimitFlags & 0x100
                    and 0 < actual.ProcessMemoryLimit <= limit):
                return False
            _job_handle = handle  # Keep the unnamed job alive until worker exit.
            keep = True
            return True
        finally:
            if not keep:
                k.CloseHandle(handle)
    except (AttributeError, OSError, ValueError, TypeError):
        return False


def send_result(pipe, metadata, payload=b""):
    """Only bounded JSON plus bytes; no pickle deserialization of worker replies."""
    raw = json.dumps(metadata, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(raw) > MAX_METADATA or len(payload) > MAX_PAYLOAD:
        raise WorkerError("Worker result exceeds limit.")
    pipe.send_bytes(struct.pack("!I", len(raw)) + raw + payload)


def call_worker(target, args, timeout):
    """Start a worker and supervise complete receipt, not just first pipe bytes."""
    deadline = time.monotonic() + timeout
    ctx = mp.get_context("spawn")
    recv, send = ctx.Pipe(duplex=False)
    worker = ctx.Process(target=target, args=(*args, send), daemon=True)
    started = False
    reader = None
    results = queue.Queue(maxsize=1)

    def receive():
        try:
            raw = recv.recv_bytes(MAX_METADATA + MAX_PAYLOAD + 4)
            if len(raw) < 4:
                raise ValueError
            amount = struct.unpack_from("!I", raw)[0]
            if not 0 < amount <= MAX_METADATA or 4 + amount > len(raw) or len(raw) - 4 - amount > MAX_PAYLOAD:
                raise ValueError
            results.put((json.loads(raw[4:4+amount]), raw[4+amount:], None))
        except (OSError, EOFError, ValueError, RecursionError, UnicodeError):
            results.put((None, b"", "Worker result was incomplete or invalid."))

    try:
        worker.start()
        started = True
        send.close()
        reader = threading.Thread(target=receive, daemon=True)
        reader.start()
        remaining = max(0, deadline - time.monotonic())
        try:
            meta, payload, error = results.get(timeout=remaining)
        except queue.Empty as exc:
            raise WorkerError("Worker exceeded time limit; no complete result.") from exc
        if error:
            raise WorkerError(error)
        return meta, payload
    except (OSError, EOFError, RuntimeError, ValueError) as exc:
        raise WorkerError("Worker could not complete.") from exc
    finally:
        send.close()
        if started:
            worker.join(timeout=.25)
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=1)
            if worker.is_alive():
                worker.kill()
                worker.join(timeout=1)
            if not worker.is_alive():
                worker.close()
        recv.close()
        if reader is not None:
            reader.join(timeout=.25)
