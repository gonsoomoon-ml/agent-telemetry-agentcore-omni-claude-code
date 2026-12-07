import re

import sample_repo


def test_chain_shape():
    chain = sample_repo.chain()
    assert chain[0] == sample_repo.ENTRY and len(chain) == len(set(chain)) and 18 <= len(chain) <= 40
    assert len(sample_repo.FILES) >= len(chain) + 4
    for path in chain:
        lines = sample_repo.FILES[path].splitlines()
        assert 30 <= len(lines) <= 90, path
        assert "Synthetic sample code" in lines[0], path


def test_chain_goes_one_way():
    for path in sample_repo.chain()[:-1]:
        assert len(re.findall(r'#include "([^"]+)"', sample_repo.FILES[path])) == 1, path


def test_expected_points():
    chain = sample_repo.chain()
    assert len(sample_repo.EXPECTED_POINTS) == 4
    for file, symbol in sample_repo.EXPECTED_POINTS:
        assert symbol in sample_repo.FILES[file] and "rtx_timer" in symbol.lower() and chain.index(file) >= 7
    assert sample_repo.EXPECTED_POINTS[-1][0] == chain[-1]
