"""The actual experimental run CLI must opt in to specific bridge bots."""
import contextlib
import io
import os
import tempfile
import unittest
from unittest.mock import patch
from skyski_msn.__main__ import main

class BridgeCLI(unittest.TestCase):
    def run_cli(self, bridge_args):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {
            "SKYSKI_CROSSTALK_ACCOUNT":"fixture@example.invalid",
            "SKYSKI_CROSSTALK_PASSWORD":"synthetic",
            "SKYSKI_TELEGRAM_TOKEN":"123:synthetic",
            "SKYSKI_MSN_ADMIN_KEY":"fixture"
        }), patch("skyski_msn.__main__.Runtime") as runtime, patch("skyski_msn.__main__.AdminServer"), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ret=main(["run","--bot-id","123","--state-dir",d,"--acknowledge-legacy-plaintext",*bridge_args])
            return ret, runtime

    def test_default_deny(self):
        code,runtime=self.run_cli([])
        self.assertEqual(code,0)
        self.assertEqual(runtime.call_args.args[1].bridges,frozenset())

    def test_explicit_allowlist(self):
        code,runtime=self.run_cli(["--bridge-bot-id","777","--bridge-bot-id","888"])
        self.assertEqual(code,0)
        self.assertEqual(runtime.call_args.args[1].bridges,frozenset({777,888}))

    def test_self_or_invalid_denied(self):
        for bot in ("123","0","-1","9007199254740992"):
            with self.subTest(bot=bot):
                code,runtime=self.run_cli(["--bridge-bot-id",bot])
                self.assertEqual(code,1)
                runtime.assert_not_called()
