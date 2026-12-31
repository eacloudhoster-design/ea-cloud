import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import connector as c

ROW = {"broker": "puprime", "server": "PUPrime-Demo 6", "login": "12345"}


class Connector(unittest.TestCase):
    def test_isolation(self):
        key, content = c.settings(ROW)
        self.assertNotIn("Password", content)
        self.assertIn("Enabled=0", content)
        self.assertIn("AllowLiveTrading=0", content)
        self.assertEqual(key, c.settings(dict(ROW, server="puprime-demo 6"))[0])
        self.assertNotEqual(key, c.settings(dict(ROW, login="12346"))[0])
        self.assertNotEqual(key, c.settings(dict(ROW, server="Other"))[0])

    def test_reject_injection(self):
        for server in ("demo\r\n[Experts]", "../data", "fake=server", "demo\0"):
            with self.assertRaises(c.Stop):
                c.settings(dict(ROW, server=server))
        with self.assertRaises(c.Stop):
            c.settings(dict(ROW, password="unexpected"))
        with self.assertRaises(c.Stop):
            c.redeem("eahostmt5://launch/" + "a"*64 + "?server=bad")

    def test_launch(self):
        ui = Mock()
        with tempfile.TemporaryDirectory() as tmp, patch.object(c, "ROOT", Path(tmp)), \
             patch.dict(sys.modules, {"tkinter": ui, "msvcrt": Mock()}), \
             patch.object(c, "check_terminal") as check, patch.object(c.subprocess, "Popen") as run:
            source = Path(tmp) / "terminal64.exe"
            source.write_bytes(b"simulated")
            ui.filedialog.askopenfilename.return_value = str(source)
            ui.messagebox.askyesno.return_value = False
            c.launch(ROW)
            run.assert_not_called()
            ui.messagebox.askyesno.return_value = True
            c.launch(ROW)
            run.assert_called_once()
            args = run.call_args.args[0]
            self.assertNotEqual(Path(args[0]), source)
            self.assertEqual(args[1], "/portable")
            self.assertIn("Login=12345", Path(args[2].removeprefix("/config:")).read_text())
            check.side_effect = c.Stop("running")
            with self.assertRaises(c.Stop):
                c.launch(ROW)
            run.assert_called_once()

    def test_ticket_only_goes_to_fixed_api(self):
        with patch.object(c.urllib.request, "build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = c.json.dumps(ROW).encode()
            token = "b" * 64
            self.assertEqual(c.redeem("eahostmt5://launch/" + token), ROW)
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, "https://eahost.co.za/api/terminal-launch/redeem")
            self.assertEqual(c.json.loads(request.data), {"ticket": token})
            with self.assertRaises(c.Stop):
                c.NoRedirect().redirect_request()

    def test_publisher_and_running_checks_fail_closed(self):
        with patch.object(c.os, "environ", {"SystemRoot": "Windows"}), \
             patch.object(c.subprocess, "CREATE_NO_WINDOW", 0, create=True), \
             patch.object(c.subprocess, "run") as run:
            for code in [1, 2, 3]:
                run.return_value.returncode = code
                with self.assertRaises(c.Stop):
                    c.check_terminal("terminal64.exe")
