"""Optional serial CPU stencil kernels, with no reference-path LLVM import.

The driver owns validation, snapshot scheduling and callback ordering.
Each compiled pass fuses native updates and diagnostics; no fastmath or
parallel reductions. All state buffers are float64 and preallocated.
"""
import math
from numba import njit


@njit(cache=False, fastmath=False, nogil=True, error_model="numpy")
def magnetic_1d(e, h, out, ep, mu, coefficient, dx, periodic):
    electric = 0.0
    magnetic = 0.0
    finite = True
    n = h.size
    for i in range(n):
        value = e[i]
        right = 0 if periodic and i == n - 1 else i + 1
        old = h[i]
        new = old - coefficient[i] * ((e[right] - value) / dx)
        out[i] = new
        electric += ep[i] * value * value
        magnetic += mu[i] * old * new
        finite = finite & math.isfinite(value) & math.isfinite(old) & math.isfinite(new)
    if not periodic:
        electric += ep[n] * e[n] * e[n]
        finite = finite & math.isfinite(e[n])
    energy = 0.5 * dx * (electric + magnetic)
    if not (finite and math.isfinite(energy)):
        raise FloatingPointError("nonfinite defined output")
    return energy


@njit(cache=False, fastmath=False, nogil=True, error_model="numpy")
def electric_1d(e, h, out, a, b, sig, current, density, dt, dx, periodic):
    work = 0.0
    loss = 0.0
    finite = True
    n = h.size
    # PEC endpoints are zero in BOTH buffers; the driver rejects boundary
    # currents and nonzero initial boundary E. Their work/loss is exactly zero.
    first = 0 if periodic else 1
    for i in range(first, n):
        old = e[i]
        source = current[i]
        left = n - 1 if i == 0 else i - 1
        curl = -(h[i] - h[left]) / dx
        new = a[i] * old + b[i] * (curl - source)
        out[i] = new
        mid = (old + new) / 2.0
        heat = dt * sig[i] * mid * mid
        density[i] += heat
        work += source * mid
        loss += heat
        finite = finite & math.isfinite(new) & math.isfinite(density[i])
    w = -dt * dx * work
    q = dx * loss
    if not (finite and math.isfinite(w) and math.isfinite(q)):
        raise FloatingPointError("nonfinite defined output")
    return w, q


@njit(cache=False, fastmath=False, nogil=True, error_model="numpy")
def magnetic_2d(e, hx, hy, px, py, ep, mx, my, cx, cy, dx, dy):
    # All H updates depend only on old E; divergence uses native OLD B.
    # Split the extra native row/column from the rectangular cell loop.
    nx, ny = e.shape[0] - 1, e.shape[1] - 1
    electric = 0.0
    magnetic_x = 0.0
    magnetic_y = 0.0
    maximum = 0.0
    finite = True
    for i in range(nx):
        for j in range(ny):
            value = e[i, j]
            old_x = hx[i, j]
            old_y = hy[i, j]
            bx = mx[i, j] * old_x
            by = my[i, j] * old_y
            new_x = old_x - cx[i, j] * ((e[i, j + 1] - value) / dy)
            new_y = old_y + cy[i, j] * ((e[i + 1, j] - value) / dx)
            px[i, j] = new_x
            py[i, j] = new_y
            electric += ep[i, j] * value * value
            magnetic_x += bx * new_x
            magnetic_y += by * new_y
            div = ((mx[i + 1, j] * hx[i + 1, j] - bx) / dx
                   + (my[i, j + 1] * hy[i, j + 1] - by) / dy)
            maximum = max(maximum, abs(div))
            finite = (finite & math.isfinite(value) & math.isfinite(old_x)
                      & math.isfinite(old_y) & math.isfinite(new_x)
                      & math.isfinite(new_y) & math.isfinite(div))
        # Last E column and the extra Hy face column.
        value = e[i, ny]
        old_y = hy[i, ny]
        new_y = old_y + cy[i, ny] * ((e[i + 1, ny] - value) / dx)
        py[i, ny] = new_y
        electric += ep[i, ny] * value * value
        magnetic_y += (my[i, ny] * old_y) * new_y
        finite = finite & math.isfinite(value) & math.isfinite(old_y) & math.isfinite(new_y)
    # Last E row and the extra Hx face row.
    for j in range(ny):
        value = e[nx, j]
        old_x = hx[nx, j]
        new_x = old_x - cx[nx, j] * ((e[nx, j + 1] - value) / dy)
        px[nx, j] = new_x
        electric += ep[nx, j] * value * value
        magnetic_x += (mx[nx, j] * old_x) * new_x
        finite = finite & math.isfinite(value) & math.isfinite(old_x) & math.isfinite(new_x)
    electric += ep[nx, ny] * e[nx, ny] * e[nx, ny]
    finite = finite & math.isfinite(e[nx, ny])
    energy = 0.5 * dx * dy * (electric + magnetic_x + magnetic_y)
    if not (finite and math.isfinite(energy)):
        raise FloatingPointError("nonfinite defined output")
    return energy, maximum


@njit(cache=False, fastmath=False, nogil=True, error_model="numpy")
def electric_2d(e, hx, hy, out, a, b, sig, current, density, dt, dx, dy):
    nx, ny = e.shape[0] - 1, e.shape[1] - 1
    work = 0.0
    loss = 0.0
    finite = True
    # Fixed PEC boundaries stay zero in both buffers; source and initial
    # boundary data have already been validated. No boundary work or heat.
    for i in range(1, nx):
        for j in range(1, ny):
            old = e[i, j]
            source = current[i, j]
            curl = ((hy[i, j] - hy[i - 1, j]) / dx
                    - (hx[i, j] - hx[i, j - 1]) / dy)
            new = a[i, j] * old + b[i, j] * (curl - source)
            out[i, j] = new
            mid = (old + new) / 2.0
            heat = dt * sig[i, j] * mid * mid
            density[i, j] += heat
            work += source * mid
            loss += heat
            finite = finite & math.isfinite(new) & math.isfinite(density[i, j])
    w = -dt * dx * dy * work
    q = dx * dy * loss
    if not (finite and math.isfinite(w) and math.isfinite(q)):
        raise FloatingPointError("nonfinite defined output")
    return w, q
