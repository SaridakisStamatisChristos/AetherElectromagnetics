"""SI constants: conventional educational permeability, not modern exact mu0."""
import math
C0 = 299792458.0
MU0 = 4 * math.pi * 1e-7
EPS0 = 1 / (MU0 * C0**2)
CONSTANT_SET = "educational_mu0_v1"
