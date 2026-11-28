"""Chronological Walk-Forward Validation without Future Data Leakage."""
import numpy as np
from typing import Generator, Tuple
from sklearn.model_selection import TimeSeriesSplit


class WalkForwardValidator:
    """
    Implements expanding-window cross-validation for chronological time-series.
    Guarantees no future observations bleed into past training sets.
    """

    def __init__(self, n_splits: int = 4, min_train_size: int = 40):
        self.n_splits = n_splits
        self.min_train_size = min_train_size

    def split(self, n_samples: int) -> Generator[Tuple[np.ndarray, np.ndarray], None, None]:
        """Yields (train_indices, test_indices) adhering to strict chronological order."""
        if n_samples <= self.min_train_size + self.n_splits:
            # Fallback for very short series
            train_idx = np.arange(0, int(n_samples * 0.7))
            test_idx = np.arange(int(n_samples * 0.7), n_samples)
            yield train_idx, test_idx
            return

        tscv = TimeSeriesSplit(n_splits=self.n_splits, max_train_size=None)
        for train_idx, test_idx in tscv.split(np.arange(n_samples)):
            if len(train_idx) >= self.min_train_size:
                yield train_idx, test_idx
