"""
Online play through a Cloudflare "quick tunnel".

`cloudflared` (Cloudflare's small free command-line program) makes an
outbound connection from this computer to Cloudflare and hands back a
public https://something.trycloudflare.com address that forwards to the
game server. Players can then join from any network - cellular, home
Wi-Fi, a campus network that isolates devices - not just the host's own
Wi-Fi. No account or login is needed for quick tunnels.

The tunnel is best-effort: if cloudflared isn't installed, there's no
internet, or it can't start, the game carries on with the local Wi-Fi
address (see GameServer.join_url).

Install cloudflared once:
    Windows:       winget install --id Cloudflare.cloudflared
    Raspberry Pi:  download the arm64 build from github.com/cloudflare/cloudflared/releases
or drop the program into the project's tools/ folder.
"""

import os
import re
import shutil
import subprocess
import sys
import threading
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_URL_RE = re.compile(r"https://[a-z0-9][a-z0-9-]*\.trycloudflare\.com")
START_TIMEOUT = 30.0
READY_GRACE = 12.0         # max wait for the tunnel to register after its address appears

INSTALL_HINT = "winget install --id Cloudflare.cloudflared"


def find_cloudflared():
    """Path to the cloudflared program, or None if it isn't installed."""
    exe = "cloudflared.exe" if os.name == "nt" else "cloudflared"
    for candidate in (os.path.join(_ROOT, "tools", exe), os.path.join(_ROOT, exe)):
        if os.path.isfile(candidate):
            return candidate
    found = shutil.which("cloudflared")
    if found:
        return found
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                     os.environ.get("LOCALAPPDATA")):
            if base:
                for sub in ("cloudflared", os.path.join("Programs", "cloudflared")):
                    p = os.path.join(base, sub, exe)
                    if os.path.isfile(p):
                        return p
    return None


class Tunnel:
    """One tunnel per hosted game. status is one of:
    "idle" | "starting" | "ready" | "missing" | "failed"."""

    def __init__(self, port):
        self.port = port
        self.status = "idle"
        self.url = None
        self.error = ""
        self._proc = None
        self._lock = threading.Lock()

    def start(self):
        """Begin connecting in the background and return immediately."""
        exe = find_cloudflared()
        if exe is None:
            self.status = "missing"
            return
        self.status = "starting"
        threading.Thread(target=self._run, args=(exe,), daemon=True).start()

    def _run(self, exe):
        # http2 rather than the default QUIC: it gets through restrictive
        # (campus / corporate) networks that block UDP.
        cmd = [exe, "tunnel", "--url", f"http://127.0.0.1:{self.port}",
               "--no-autoupdate", "--protocol", "http2"]
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = 0x08000000        # CREATE_NO_WINDOW
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, text=True, bufsize=1, **kwargs)
        except OSError as e:
            self.error = str(e)
            self.status = "failed"
            return
        with self._lock:
            self._proc = proc
        deadline = time.time() + START_TIMEOUT

        def _watchdog():
            while time.time() < deadline and self.status == "starting":
                time.sleep(0.25)
            if self.status == "starting":
                self.error = "timed out waiting for Cloudflare"
                self.status = "failed"
                self.stop()
        threading.Thread(target=_watchdog, daemon=True).start()

        # cloudflared prints the public address a moment BEFORE the tunnel is
        # actually connected to Cloudflare. Handing the link out that early
        # means the first phones to scan it hang or fail, so wait for the
        # "Registered tunnel connection" line (or a short grace period).
        pending_url = None

        def _grace():
            time.sleep(READY_GRACE)
            if self.status == "starting" and pending_url:
                self.url = pending_url
                self.status = "ready"
        try:
            for line in proc.stdout:
                if self.status != "starting":
                    continue
                if pending_url is None:
                    m = _URL_RE.search(line)
                    if m:
                        pending_url = m.group(0) + "/"
                        threading.Thread(target=_grace, daemon=True).start()
                if pending_url and "Registered tunnel connection" in line:
                    self.url = pending_url
                    self.status = "ready"
        except (OSError, ValueError):
            pass
        proc.wait()
        if self.status == "starting":
            self.error = "cloudflared exited"
            self.status = "failed"
        elif self.status == "ready" and self._proc is not None:
            # the tunnel dropped mid-game: fall back to the local address
            self.url = None
            self.error = "tunnel closed"
            self.status = "failed"

    def stop(self):
        with self._lock:
            proc, self._proc = self._proc, None
        if proc is not None:
            try:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
            except OSError:
                pass
        if self.status in ("starting", "ready"):
            self.status = "idle"
        self.url = None
