"""Never change real Tailscale settings during tests."""
from contextlib import redirect_stdout
from io import StringIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from server.tailnet import announce

DOMAIN="table.example.ts.net:443"
TARGET="http://127.0.0.1:8274"
ROUTE={"TCP":{"443":{"HTTPS":True}},"Web":{DOMAIN:{"Handlers":{"/":{"Proxy":TARGET}}}}}

class Tailnet(unittest.TestCase):
    def configure(self,configs,enable=True,denied=False,bind="0.0.0.0"):
        host=SimpleNamespace(server_address=(bind,8274),server_port=8274)
        out=StringIO()
        with patch("server.tailnet.shutil.which",return_value="/usr/bin/tailscale"), \
             patch("server.tailnet.subprocess.check_output",side_effect=list(map(json.dumps,configs))), \
             patch("server.tailnet.subprocess.run") as change,redirect_stdout(out):
            change.return_value=SimpleNamespace(returncode=int(denied),stderr="Access denied",stdout="")
            announce(host,enable)
        return out.getvalue(),change

    def test_plain_launch_is_read_only_and_recognizes_existing_table(self):
        for config,expected in ((None,False),(ROUTE,True),(dict(ROUTE,AllowFunnel={DOMAIN:True}),False)):
            text,change=self.configure([config],False)
            self.assertEqual("https://table.example.ts.net/" in text,expected)
            change.assert_not_called()

    def test_setup_targets_only_the_game_and_is_idempotent(self):
        text,change=self.configure([{},ROUTE])
        self.assertIn("https://table.example.ts.net/",text)
        self.assertEqual(change.call_count,1)
        self.assertEqual(change.call_args.args[0],["tailscale","serve","--bg","--https=443",TARGET])
        _,change=self.configure([ROUTE])
        change.assert_not_called()

    def test_existing_services_and_local_only_binding_are_preserved(self):
        for config in ({"TCP":{"443":{"HTTPS":True}}},{"AllowFunnel":{DOMAIN:True}},
                       dict(ROUTE,Web={DOMAIN:{"Handlers":{"/":{"Proxy":"http://127.0.0.1:3000"}}}})):
            text,change=self.configure([config])
            self.assertNotIn("https://table.example.ts.net/",text)
            change.assert_not_called()
        _,change=self.configure([],bind="127.0.0.1")
        change.assert_not_called()

    def test_permission_error_prints_only_the_scoped_setup_command(self):
        text,change=self.configure([{}],denied=True)
        self.assertIn("sudo tailscale serve --bg --https=443 "+TARGET,text)
        self.assertNotIn("--operator",text)
        self.assertEqual(change.call_count,1)
