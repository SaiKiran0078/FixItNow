import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(importlib.util.find_spec("fastapi") is not None, reason="real fastapi is installed: tests/test_api.py covers the routes")


def test_route_handlers_work_with_a_standin_for_fastapi():
    out = subprocess.run([sys.executable, str(Path(__file__).with_name("standin_smoke.py"))], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "standin smoke OK" in out.stdout
