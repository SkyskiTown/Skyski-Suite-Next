#!/usr/bin/env python3
"""Actual isolated C6P ViaProxy/Velocity/HZL/Spigot/PAPI/TGBridge -> Suite outbox.
No real external account or credentials; no claim of graphical clients or external MSN delivery.
"""
import argparse
import collections
import http.server
import io
import pathlib
import re
import secrets
import shutil
import sys
import threading
import time

from test_local import (FakeAPI, TOKEN, GROUP, OTHER, INBOUND, WRONG,
                        VERSION_TEMPLATE, UNKNOWN_VERSION, select_port, suite_round_trip)

PAPI_SHA = "fde03259f5af6938f3c33eeb4d814000a1adabf1d2304ce14970be81f609a437"
EXPANSION_SHA = "7ab5b4cef5ba245c50f7f459cde1751a063440a87cb333d30aa1ba7a83d5065f"
KOTLIN_SHA = "9327731da563386fa9d73ec214a6696e8811d47e7828ef32d285589ff10419d4"
MESSAGE_47 = "SUITE_VERSION_47_%hzlvps_client_version%"
MESSAGE_107 = "SUITE_VERSION_107_测试"


def main():
    boot=argparse.ArgumentParser(add_help=False)
    boot.add_argument("--compat-source", required=True, type=pathlib.Path)
    initial,_=boot.parse_known_args()
    # Use the locally verified, immutable C6P source checkout, not a downloaded script.
    sys.path.insert(0,str(initial.compat_source.resolve()/"integration"))
    from live_stack_boot import path_args, NAME, PEER_NAME, string
    from live_c6p_version import VersionStack, VersionFixture, VIA_SHA
    from live_viaproxy_legacy import LegacyClient, old_world, alive, old_help
    from live_hzl_auth import observe, joins, wait_play, read_string
    from prepare_hzl_runtime import sha256

    p=argparse.ArgumentParser(description=__doc__,parents=[boot])
    path_args(p)
    for name in ("viaproxy","bridge","papi-jar","papi-expansion","dist"):
        p.add_argument("--"+name,type=pathlib.Path,required=True)
    p.add_argument("--tgbridge-sha",required=True)
    p.add_argument("--key-mode",required=True,choices=("good","wrong"))
    p.add_argument("--allow-isolated-cleartext-synthetic",action="store_true",required=True)
    p.add_argument("--eula-accepted",action="store_true",required=True)
    a=p.parse_args()
    if not a.diagnostics or not a.gameplay or a.connection_debug or a.backend_debug:
        p.error("only private diagnostic/gameplay fixture, no debugger")
    if not re.fullmatch("[0-9a-f]{64}",a.tgbridge_sha):
        p.error("pin exact newly built adapter SHA-256")
    a.mode="barrier"
    port,kotlin=select_port(a.dist.resolve())
    for artifact,expected in [(port,a.tgbridge_sha),(kotlin,KOTLIN_SHA),
                              (a.papi_jar,PAPI_SHA),(a.papi_expansion,EXPANSION_SHA)]:
        if sha256(artifact)!=expected: raise ValueError("pinned input mismatch: "+artifact.name)
        print("PASS SUITE_INPUT "+artifact.name+" SHA256="+expected,flush=True)

    api=FakeAPI()
    endpoint=http.server.ThreadingHTTPServer(("127.0.0.1",0),api.handler())
    threading.Thread(target=endpoint.serve_forever,daemon=True).start()

    class Stack(VersionStack):
        mode=a.key_mode
        def fixture_additions(self):
            flags=super().fixture_additions()
            plugins=self.backend/"plugins"
            for src,name in [(port,"tgbridge.jar"),(kotlin,"KotlinMC.jar"),
                      (a.papi_jar,"PlaceholderAPI.jar"),(a.papi_expansion,"hzlvps-version-placeholders.jar")]:
                shutil.copyfile(src,plugins/name)
            cfg=plugins/"PlaceholderAPI";cfg.mkdir()
            (cfg/"config.yml").write_text("check_updates: false\ncloud_enabled: false\nuse_adventure_provided_replacer: false\n")
            cfg=plugins/"tgbridge";cfg.mkdir()
            (cfg/"config.yml").write_text(f'''botToken: "{TOKEN}"
chats:
  - name: global
    isDefault: true
    chatId: {GROUP}
    minecraftFormat: "<aqua><sender></aqua>: <text>"
    telegramFormat: "{VERSION_TEMPLATE}"
events:
  enableStartMessages: false
  enableStopMessages: false
  joinMessages: "false"
  enableLeaveMessages: false
advanced:
  botApiUrl: "http://127.0.0.1:{endpoint.server_port}"
version: 4
''',encoding="utf-8")
            return flags

    class ObservedClient(LegacyClient):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs); self.inbound_count=0
        def read(self):
            pid,r=super().read()
            if self.state=="play" and pid==self.ids["chat"]:
                message=read_string(io.BytesIO(r.getvalue()[r.tell():]))
                if INBOUND in message:self.inbound_count+=1
                if WRONG in message:raise AssertionError("foreign group in client")
            return pid,r
        def normal_chat(self,message):
            assert alive(self) and self.world_proven and message in (MESSAGE_47,MESSAGE_107)
            self.send(self.ids["chat_tx"],string(message))

    stack=Stack(a)
    via=VersionFixture(stack,a.viaproxy,a.bridge,VIA_SHA)
    passed=0
    def check(condition,label):
        nonlocal passed
        if not condition: raise AssertionError(label)
        passed+=1;print("PASS "+label,flush=True)
    def until(predicate, clients=(), timeout=25):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if predicate():return True
            if clients:
                for client in clients:client.pump(.15)
                if not all(alive(c) for c in clients):return False
            else:time.sleep(.2)
        return False
    def register(c,others=()):
        before=joins(stack,c.name)
        check(wait_play(c,others=others) and observe(stack,c.name)[0] is None
              and joins(stack,c.name)==before,"SV-WAIT-"+str(c.protocol))
        password=secrets.token_hex(16)
        old=c.chunks;start=len(stack.logs()[0])
        c.command("register "+password+" "+password)
        auth_world=old_world(stack,c,before,old,start,others=others)
        auth,profiles=observe(stack,c.name)
        check(bool(auth_world and auth and auth[0] and auth[0]!=password and profiles and alive(c)),
              "SV-AUTH-WORLD-"+str(c.protocol))
        return auth,profiles
    def messages(marker):
        with api.lock:return [m["text"] for m in api.sent if marker in m["text"]]

    try:
        stack.start();via.start()
        check(until(lambda: "pollTask started" in stack.logs()[0]),"SV-TGBRIDGE-POLL")
        check("HZLVPS PlaceholderAPI expansion registered" in stack.logs()[0],"SV-PAPI-REGISTERED")
        with ObservedClient(via,47,NAME) as first:
            auth,profile=register(first)
            with ObservedClient(via,107,PEER_NAME) as second:
                auth2,profile2=register(second,(first,))
                check(auth[2]!=auth2[2] and profile!=profile2,"SV-TWO-DISTINCT-SESSIONS")
                check(old_help(stack,first,(second,)) and old_help(stack,second,(first,)),"SV-BUKKIT-COMMANDS")
                expectations={MESSAGE_47:"1.8.x|47|26.4",MESSAGE_107:"1.9|107|26.4"}
                if a.key_mode=="wrong":expectations={marker:UNKNOWN_VERSION for marker in expectations}
                first.normal_chat(MESSAGE_47);second.normal_chat(MESSAGE_107)
                check(until(lambda: all(messages(marker) for marker in expectations),(first,second)),
                      "SV-REAL-PLAYER-CHAT")
                for marker,expected in expectations.items():
                    items=messages(marker)
                    check(len(items)==1 and expected in items[0],"SV-REAL-PAPI-TAG-"+("47" if marker==MESSAGE_47 else "107"))
                # Deliberate literal PAPI token in actual player chat must stay literal.
                check("%hzlvps_client_version%" in messages(MESSAGE_47)[0],"SV-CHAT-TEXT-NOT-TEMPLATE")
                api.message(OTHER,WRONG)
                suite_round_trip(api, stack.root/"suite-version-fixture",expectations)
                check(True,"SV-ACTUAL-SUITE-ROUTER-AND-MSN-OUTBOX")
                check(until(lambda:first.inbound_count==second.inbound_count==1,(first,second)),
                      "SV-MSN-FIXTURE-RETURN-TO-BOTH-CLIENTS")
                first.pump(1);second.pump(1)
                check(first.inbound_count==second.inbound_count==1
                      and not messages(INBOUND) and WRONG not in stack.logs()[0]
                      and all(len(messages(marker))==1 for marker in expectations),
                      "SV-NO-ECHO-DUPLICATE-OR-CROSS-GROUP")
        actual=collections.Counter(int(n) for n in re.findall(r"HZLVPS_VERSION backend observed protocol=(\d+) version=",stack.logs()[0]))
        unknown=stack.logs()[0].count("HZLVPS_VERSION backend unknown")
        check((actual==collections.Counter({47:1,107:1}) and unknown==0) if a.key_mode=="good"
              else (not actual and unknown==2),"SV-EXACT-BACKEND-METADATA")
        print(f"SUITE_VERSION_RESULT mode={a.key_mode} passed={passed} failed=0",flush=True)
        return 0
    except Exception as error:
        # No raw secrets, private paths, or token log statements in the published evidence.
        print(f"SUITE_VERSION_RESULT mode={a.key_mode} passed={passed} failed=1 type={type(error).__name__}",flush=True)
        if isinstance(error,AssertionError):print("FAILED "+str(error),flush=True)
        return 1
    finally:
        try:
            via.stop()
        finally:
            try:stack.stop()
            finally:endpoint.shutdown();endpoint.server_close()

if __name__=="__main__":
    raise SystemExit(main())
