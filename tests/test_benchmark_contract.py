import numpy as np
import pytest
from aetherelectromagnetics.yee import yee1d,tmz2d
from aetherelectromagnetics.validation import DomainError
def test_exact_snapshot_schedule():
    for run in (yee1d(1,16,10,mode=1,save_indices=[0,3,7,10]),tmz2d([1,1],[8,8],10,mode=[1,1],save_indices=[0,3,7,10])):
        np.testing.assert_allclose(run["time_E_s"]/run["dt_s"],[0,3,7,10])
        assert len(run["diagnostic_time_s"])==11
    with pytest.raises(DomainError):yee1d(1,16,10,save_indices=[1,10])
