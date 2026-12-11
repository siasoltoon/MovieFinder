import re
import shutil
import subprocess

import pytest

import app as movie_app


def test_inline_javascript_syntax():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed; inline JavaScript syntax check skipped.")
    html = movie_app.home().body.decode("utf-8")
    match = re.search(r"<script>(.*?)</script>", html, flags=re.DOTALL)
    assert match, "Homepage must contain its application script."
    result = subprocess.run(
        [node, "--check", "-"],
        input=match.group(1),
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
