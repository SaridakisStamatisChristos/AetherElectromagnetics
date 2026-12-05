"""Local SI electromagnetic field laboratory."""
from .constants import C0,EPS0,MU0
from .analytic import coulomb,uniform_e,wire,loop,plane_wave,interface
from .fv import scalar_fv,electrostatic,magnetostatic
from .yee import yee1d,tmz2d
from .sdk import load_project,validate,solve,evaluate_points,load_run,sweep,capabilities
from .figure import make_figure
from .export import export
