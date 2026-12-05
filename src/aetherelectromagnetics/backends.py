"""Explicit optional-backend selection without importing LLVM on NumPy runs."""
from importlib.metadata import PackageNotFoundError, version
from .validation import DomainError


def numba_status():
    try:
        return {"installed": True, "version": version("numba"),
                "method": "yee_numba", "runtime_verified": False}
    except PackageNotFoundError:
        return {"installed": False, "version": None, "method": "yee_numba",
                "runtime_verified": False, "reason": "Install the accelerated extra"}


def select(backend):
    if backend == "numpy":
        return None
    if backend != "numba":
        raise DomainError("backend must be numpy or numba")
    try:
        from numba import config
        if config.DISABLE_JIT:
            raise DomainError("Numba JIT is disabled; select yee_reference or enable JIT")
        from . import accelerated
        return accelerated
    except (ImportError, OSError) as exc:
        raise DomainError("Numba unavailable; install a compatible accelerated extra or select yee_reference") from exc
