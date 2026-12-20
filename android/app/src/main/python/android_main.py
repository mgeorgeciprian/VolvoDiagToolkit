"""Entry point the Android app calls (through Chaquopy) to run the dashboard.

Blocks until the server stops. Returns "" on a clean stop, or the error text the
app should show (adapter not answering, no definitions, ...).
"""

import io
import os
import sys
import traceback


class _Tee(io.TextIOBase):
    """Keep what the toolkit prints to stderr so the app can show it."""

    def __init__(self, inner):
        self.inner = inner
        self.text = []

    def write(self, s):
        self.text.append(s)
        try:
            self.inner.write(s)
        except Exception:  # noqa: BLE001
            pass
        return len(s)

    def flush(self):
        try:
            self.inner.flush()
        except Exception:  # noqa: BLE001
            pass


def build_argv(files_dir, fake, http_port, bridge_port, ms_can, fast=False):
    argv = ["--definitions", os.path.join(files_dir, "definitions", "volvo")]
    if fake:
        return argv + ["serve", "--fake", "--host", "127.0.0.1", "--port", str(http_port)]
    argv += ["--transport", "elm"]
    if ms_can:
        argv.append("--elm-ms-can")
    if fast:
        argv.append("--elm-fast")
    return argv + ["serve", "--host", "127.0.0.1", "--port", str(http_port),
                   "--elm-port", "socket://127.0.0.1:%d" % bridge_port]


def start(files_dir, fake, http_port, bridge_port, ms_can, fast=False):
    from volvo_diag import cli

    # config-cem.yaml and the DTC catalogue are looked up relative to the cwd
    # when they are not next to the package (the package lives inside the APK).
    os.chdir(files_dir)
    tee = _Tee(sys.stderr)
    sys.stderr = tee
    try:
        code = cli.main(build_argv(files_dir, bool(fake), int(http_port),
                                   int(bridge_port), bool(ms_can), bool(fast)))
    except SystemExit as exc:
        code = exc.code
    except Exception:  # noqa: BLE001
        return traceback.format_exc()
    finally:
        sys.stderr = tee.inner
    if code in (0, None):
        return ""
    return "".join(tee.text).strip() or "the dashboard stopped (exit %s)" % code
