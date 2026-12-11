import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def fiyatlar():
    """Rastgele ama tekrarlanabilir 3 yıllık günlük fiyat serisi."""
    gun = pd.bdate_range("2023-01-02", periods=780)
    kapanis = 100 * np.exp(np.cumsum(np.random.default_rng(7).normal(0.0005, 0.018, len(gun))))
    return pd.DataFrame({"Open": kapanis, "High": kapanis * 1.01, "Low": kapanis * 0.99,
                         "Close": kapanis, "Volume": 1_000_000}, index=gun)
