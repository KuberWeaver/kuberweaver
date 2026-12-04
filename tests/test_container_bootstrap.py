"""Contracts for the Compose deployment credential bootstrap."""
import os
import runpy
import stat
from pathlib import Path

import pytest

BOOTSTRAP = Path(__file__).resolve().parents[1] / 'ops/docker/bootstrap.py'


def test_first_start_creates_private_consistent_credentials(tmp_path):
    init = runpy.run_path(str(BOOTSTRAP))['initialize']
    bundle = init(tmp_path, os.getuid())
    app = (bundle / 'app-password').read_text().strip()
    admin = (bundle / 'postgres-password').read_text().strip()
    assert len(app) >= 32 and len(admin) >= 32 and app != admin
    assert (bundle / 'database-url').read_text().endswith(f' password={app}\n')
    assert stat.S_IMODE((bundle / 'database-url').stat().st_mode) == 0o600
    assert stat.S_IMODE((bundle / 'postgres-password').stat().st_mode) == 0o400
    saved = {file.name: file.read_bytes() for file in bundle.iterdir()}
    assert init(tmp_path, os.getuid()) == bundle
    assert {file.name: file.read_bytes() for file in bundle.iterdir()} == saved


def test_does_not_replace_partial_bundle(tmp_path):
    init = runpy.run_path(str(BOOTSTRAP))['initialize']
    bundle = init(tmp_path, os.getuid())
    expected = (bundle / 'postgres-password').read_bytes()
    (bundle / 'database-url').unlink()
    with pytest.raises(RuntimeError, match='incomplete'):
        init(tmp_path, os.getuid())
    assert (bundle / 'postgres-password').read_bytes() == expected
    assert not (bundle / 'database-url').exists()
