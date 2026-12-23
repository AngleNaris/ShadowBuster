import csv

import numpy as np
import pytest

from experiments.deshimmer.real import compare, concentration
from experiments.deshimmer.run import OUT, make


def test_energy_concentration_ignores_gain():
    assert concentration(np.zeros(10)) == 0
    assert concentration(np.ones(10)) == 90
    assert concentration(np.array([99.] + [0.] * 9)) == 10
    assert concentration(np.array([.001] + [0.] * 9)) == 10


def test_paired_measurement():
    row = compare(make(13).dirty)
    assert row['peak_frames'] > 0 and row['hit_pct'] > 0
    assert row['removed_relative_db'] < 0 and row['band_db'] < 0
    assert row['peak_start_s'] is None


def test_album_evidence():
    with (OUT / 'real-mix6.csv').open(encoding='utf8') as f:
        rows = list(csv.DictReader(f))
    assert [int(r['frames']) for r in rows] == [12677204, 10231200, 11464236]
    for row in rows:
        assert float(row['removed_90_pct_frames']) < 10
        assert abs(float(row['attack_db'])) < .01
        assert float(row['a_lufs']) == pytest.approx(float(row['b_lufs']), abs=.01)
    # Untrimmed mix6 on track two crosses the normal preset's ceiling.
    assert float(rows[1]['a_dbtp']) < -1 < float(rows[1]['b_dbtp'])
