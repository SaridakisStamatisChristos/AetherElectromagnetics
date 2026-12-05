"""Optional serial CPU stencil kernels. No import from the reference path.

The Python driver owns validation, snapshot scheduling and callback ordering.
Each compiled pass fuses native updates and diagnostics; no fastmath or
parallel reductions. All state buffers are float64 and preallocated.
"""
import math
import numpy as np
from numba import njit


@njit(cache=False, fastmath=False, nogil=True, error_model="numpy")
def magnetic_1d(e, h, out, ep, mu, coefficient, dx, periodic):
    electric = 0.0
    magnetic = 0.0
    n = h.size
    for i in range(e.size):
        value = e[i]
        electric += ep[i] * value * value
        if not math.isfinite(value):
            raise FloatingPointError("nonfinite defined output")
        if i < n:
            right = (i + 1) % n if periodic else i + 1
            old = h[i]
            new = old - coefficient[i] * ((e[right] - value) / dx)
            out[i] = new
            magnetic += mu[i] * old * new
            if not (math.isfinite(old) and math.isfinite(new)):
                raise FloatingPointError("nonfinite defined output")
    energy = 0.5 * dx * (electric + magnetic)
    if not math.isfinite(energy):
        raise FloatingPointError("nonfinite defined output")
    return energy


@njit(cache=False, fastmath=False, nogil=True, error_model="numpy")
def electric_1d(e, h, out, a, b, sig, current, density, dt, dx, periodic):
    work = 0.0
    loss = 0.0
    n = h.size
    for i in range(e.size):
        old = e[i]
        source = current[i]
        if not periodic and (i == 0 or i == n):
            new = 0.0
        else:
            left = (i - 1) % n if periodic else i - 1
            curl = -(h[i] - h[left]) / dx
            new = a[i] * old + b[i] * (curl - source)
        out[i] = new
        mid = (old + new) / 2.0
        heat = dt * sig[i] * mid * mid
        density[i] += heat
        work += source * mid
        loss += heat
        if not (math.isfinite(new) and math.isfinite(density[i])):
            raise FloatingPointError("nonfinite defined output")
    w = -dt * dx * work
    q = dx * loss
    if not (math.isfinite(w) and math.isfinite(q)):
        raise FloatingPointError("nonfinite defined output")
    return w, q


@njit(cache=False, fastmath=False, nogil=True, error_model="numpy")
def magnetic_2d(e, hx, hy, px, py, ep, mx, my, cx, cy, dx, dy):
    # All H updates depend only on old E. Divergence uses native OLD B,
    # including the signed difference on each face, not reconstructed B.
    nx, ny = e.shape[0] - 1, e.shape[1] - 1
    electric = 0.0
    magnetic_x = 0.0
    magnetic_y = 0.0
    maximum = 0.0
    for i in range(nx + 1):
        for j in range(ny + 1):
            value = e[i, j]
            electric += ep[i, j] * value * value
            if not math.isfinite(value):
                raise FloatingPointError("nonfinite defined output")
            if j < ny:
                old_x = hx[i, j]
                new_x = old_x - cx[i, j] * ((e[i, j + 1] - value) / dy)
                px[i, j] = new_x
                magnetic_x += (mx[i, j] * old_x) * new_x
                if not (math.isfinite(old_x) and math.isfinite(new_x)):
                    raise FloatingPointError("nonfinite defined output")
            if i < nx:
                old_y = hy[i, j]
                new_y = old_y + cy[i, j] * ((e[i + 1, j] - value) / dx)
                py[i, j] = new_y
                magnetic_y += (my[i, j] * old_y) * new_y
                if not (math.isfinite(old_y) and math.isfinite(new_y)):
                    raise FloatingPointError("nonfinite defined output")
            if i < nx and j < ny:
                div = ((mx[i + 1, j] * hx[i + 1, j] - mx[i, j] * hx[i, j]) / dx
                       + (my[i, j + 1] * hy[i, j + 1] - my[i, j] * hy[i, j]) / dy)
                if not math.isfinite(div):
                    raise FloatingPointError("nonfinite defined output")
                maximum = max(maximum, abs(div))
    energy = 0.5 * dx * dy * (electric + magnetic_x + magnetic_y)
    if not math.isfinite(energy):
        raise FloatingPointError("nonfinite defined output")
    return energy, maximum


@njit(cache=False, fastmath=False, nogil=True, error_model="numpy")
def electric_2d(e, hx, hy, out, a, b, sig, current, density, dt, dx, dy):
    nx, ny = e.shape[0] - 1, e.shape[1] - 1
    work = 0.0
    loss = 0.0
    for i in range(nx + 1):
        for j in range(ny + 1):
            old = e[i, j]
            source = current[i, j]
            if i == 0 or j == 0 or i == nx or j == ny:
                new = 0.0
            else:
                curl = ((hy[i, j] - hy[i - 1, j]) / dx
                        - (hx[i, j] - hx[i, j - 1]) / dy)
                new = a[i, j] * old + b[i, j] * (curl - source)
            out[i, j] = new
            mid = (old + new) / 2.0
            heat = dt * sig[i, j] * mid * mid
            density[i, j] += heat
            work += source * mid
            loss += heat
            if not (math.isfinite(new) and math.isfinite(density[i, j])):
                raise FloatingPointError("nonfinite defined output")
    w = -dt * dx * dy * work
    q = dx * dy * loss
    if not (math.isfinite(w) and math.isfinite(q)):
        raise FloatingPointError("nonfinite defined output")
    return w, q
