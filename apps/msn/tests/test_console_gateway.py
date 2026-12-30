"""Actual loopback HTTP tests for the optional, fail-closed Console gateway."""
import http.client
import json
import tempfile
import unittest
from pathlib import Path
from threading import Thread
from skyski_msn.core import Router
from skyski_msn.web import AdminServer

PROOF="synthetic-msn-gateway-"+"g"*32
SUBJECT="S"*43
HOST="msn.suite.example"

class GatewayTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.router=Router(Path(temp.name)/"msn.sqlite");self.addCleanup(self.router.close)
        self.s=AdminServer(self.router,None,0,gateway_key=PROOF,gateway_host=HOST,admin_subject=SUBJECT)
        self.t=Thread(target=self.s.serve_forever,kwargs={"poll_interval":.01});self.t.start()
        def stop():
            self.s.shutdown();self.t.join(3);self.s.server_close()
        self.addCleanup(stop)

    def request(self,path="/api/status",body=None,**overrides):
        headers={"Host":HOST,"X-Skyski-MSN-Gateway":PROOF,"X-Skyski-Subject":SUBJECT,
                 "X-Skyski-Request":"1"}
        if body is not None:headers.update({"Origin":"https://"+HOST,"Content-Type":"application/json"})
        headers.update(overrides)
        c=http.client.HTTPConnection("127.0.0.1",self.s.server_port,timeout=3)
        try:
            c.request("GET" if body is None else "POST",path,
                      None if body is None else json.dumps(body),headers)
            with c.getresponse() as response:return response.status,response.read()
        finally:c.close()

    def test_shell_and_api_require_proof_and_exact_admin(self):
        status,body=self.request("/")
        self.assertEqual(status,200);self.assertIn(b'data-auth-mode="console"',body)
        self.assertNotIn(PROOF.encode(),body);self.assertNotIn(SUBJECT.encode(),body)
        for path in ("/","/app.js","/style.css","/api/status"):
            for override in ({"X-Skyski-MSN-Gateway":""},{"X-Skyski-Subject":"X"*43},
                             {"Host":"127.0.0.1"},{"Origin":"https://evil.invalid"}):
                self.assertEqual(self.request(path,**override)[0],403)
        status,body=self.request()
        self.assertEqual(status,200);self.assertEqual(json.loads(body)["console"],"gateway_authenticated")
        self.assertEqual(self.request(**{"X-Skyski-Request":""})[0],401)

    def test_admin_room_mutation_rejects_cross_origin_and_wrong_subject(self):
        room=dict(key="test",name="Test",chat=-100,mode="public",enabled=True,replay_seconds=0,replay_limit=0)
        for override in ({"Origin":"https://evil.invalid"},{"X-Skyski-Subject":"X"*43},
                         {"X-Skyski-MSN-Gateway":"wrong"},{"X-Skyski-Request":""}):
            self.assertEqual(self.request("/api/room",room,**override)[0],401)
        self.assertEqual(self.router.rooms(),[])
        self.assertEqual(self.request("/api/room",room)[0],200)
        self.assertEqual(self.router.rooms()[0]["id"],"test")

    def test_partial_configuration_cannot_fall_back_to_local(self):
        for kwargs in (dict(gateway_key=PROOF),dict(gateway_host=HOST),
                       dict(gateway_key=PROOF,gateway_host="https://evil.invalid",admin_subject=SUBJECT),
                       dict(gateway_key=PROOF,gateway_host=HOST,admin_subject="short")):
            with self.assertRaises(ValueError):AdminServer(self.router,"k"*48,0,**kwargs)
