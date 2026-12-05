"""Domain and resource guards shared by all numerical kernels."""
import numpy as np

class DomainError(ValueError):
    pass
class ResourceLimit(DomainError):
    pass

def finite(value, name):
    try:
        raw = np.asarray(value)
        if raw.dtype.kind not in "iuf":
            raise ValueError("not real numeric")
        a = np.asarray(raw, dtype=np.float64)
    except (ValueError, TypeError, OverflowError) as e:
        raise DomainError(f"{name}: real numeric input required") from e
    if not np.all(np.isfinite(a)):
        raise DomainError(f"{name}: nonfinite")
    return a

def scalar(value, name, positive=False, nonnegative=False):
    a = finite(value, name)
    if a.ndim or (positive and a <= 0) or (nonnegative and a < 0):
        raise DomainError(f"{name}: invalid scalar")
    return float(a)

def integer(value, name, lo, hi):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) or not lo <= value <= hi:
        raise DomainError(f"{name}: integer in [{lo}, {hi}] required")
    return int(value)

def vector(value, name):
    a = finite(value, name)
    if a.shape != (3,):
        raise DomainError(f"{name}: expected three components")
    return a

def unit(value, name):
    a = vector(value, name)
    scale = np.max(abs(a))
    if scale == 0:
        raise DomainError(f"{name}: zero direction")
    a = a / scale
    return a / np.linalg.norm(a)

def points(value):
    p = finite(value, "points_m")
    if p.ndim != 2 or p.shape[1] != 3:
        raise DomainError("points_m: shape (n,3)")
    if len(p) > 2_000_000:
        raise ResourceLimit("point limit")
    return p

def native(value, shape, name, positive=False, nonnegative=False):
    a = finite(value, name)
    if a.ndim == 0:
        a = np.full(shape, float(a))
    elif a.shape == shape:
        a = a.copy()
    else:
        raise DomainError(f"{name}: expected scalar or {shape}")
    if (positive and np.any(a <= 0)) or (nonnegative and np.any(a < 0)):
        raise DomainError(f"{name}: invalid sign")
    return a

def check_output(*arrays):
    if any(not np.all(np.isfinite(a)) for a in arrays):
        raise FloatingPointError("nonfinite defined output")
