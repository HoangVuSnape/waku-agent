"""Keep the offline prototype isolated from network and microphone callers."""
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest

ANDROID = Path(__file__).resolve().parents[2] / "android"


def test_iris_offline_needs_no_network():
    manifest = ElementTree.parse(ANDROID / "AndroidManifest.xml")
    key = "{http://schemas.android.com/apk/res/android}"
    permissions = {item.get(key + "name") for item in manifest.findall("uses-permission")}
    assert "android.permission.INTERNET" not in permissions
    assert "android.permission.RECORD_AUDIO" in permissions
    service = manifest.find("application/service")
    assert service.get(key + "exported") == "false"
    assert service.get(key + "foregroundServiceType") == "microphone"


def test_iris_offline_wake(tmp_path):
    if not (shutil.which("javac") and shutil.which("java")):
        pytest.skip("Install a JDK to run the Android audio checks")
    subprocess.run(
        ["javac", "-d", str(tmp_path), "src/Speech.java", "src/Wake.java", "tests/WakeTest.java"],
        cwd=ANDROID, check=True,
    )
    subprocess.run(["java", "-cp", str(tmp_path), "vn.iris.offline.WakeTest"], check=True)
