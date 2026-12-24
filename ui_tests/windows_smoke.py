"""Exercise the actual frozen Windows executable, not the Python source."""
import io
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
from urllib.request import urlopen, Request
import zipfile


exe = Path(sys.argv[1]).resolve()
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]

base = f"http://127.0.0.1:{port}"
process = subprocess.Popen([str(exe), "serve", "--port", str(port)])
try:
    deadline = time.monotonic() + 60
    while True:
        if process.poll() is not None:
            raise RuntimeError(f"Launcher exited with {process.returncode}")
        try:
            with urlopen(base, timeout=1) as response:
                html = response.read().decode("utf-8")
            break
        except (OSError, TimeoutError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)
    assert "<title>CybShield" in html
    assert "__TOKEN__" not in html
    for route in ["/style.css", "/app.js"]:
        with urlopen(base + route, timeout=5) as response:
            assert len(response.read()) > 100
    token = re.search(r'name="cybshield-token" content="([^"]+)"', html).group(1)
    sample = io.BytesIO()
    with zipfile.ZipFile(sample, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="DEMO_PRIVATE" state="hidden"/></sheets></workbook>')
    request = Request(base + "/api/inspect", data=sample.getvalue(), headers={"X-CybShield-Token": token, "X-File-Name": "synthetic.xlsx"}, method="POST")
    with urlopen(request, timeout=5) as response:
        result = json.load(response)
    assert any(f["code"] == "HIDDEN_SHEET" for f in result["findings"])
    assert "DEMO_PRIVATE" not in json.dumps(result)
    print("CybShield: frozen Windows executable served web assets and processed synthetic data successfully.")
finally:
    if process.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], check=False, capture_output=True)
        process.wait(timeout=15)
