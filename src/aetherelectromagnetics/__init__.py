"""CPU electromagnetic field kernels."""
from .constants import C0, EPS0, MU0
from .analytic import coulomb, uniform_e, wire, loop, plane_wave, interface
from .fv import scalar_fv, electrostatic, magnetostatic
