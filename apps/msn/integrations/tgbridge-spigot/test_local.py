#!/usr/bin/env python3
"""Actual Spigot + repacked upstream TGBridge; isolated synthetic Telegram API."""
import argparse
import http.server
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent
GROUP = -1001234567890
OTHER = -1009876543210
BOT = 987654321
TOKEN = f"{BOT}:synthetic-loopback-only"
INBOUND = "TG_TO_MC_264_测试"
OUTBOUND = "MC_TO_TG_264_测试"
WRONG = "WRONG_GROUP_264"

class FakeAPI:
    def __init__(self):
        self.lock = threading.Lock()
        self.updates = []
        self.sent = []
        self.calls = []
        self.next_message = 1000
    def message(self, chat, text, actor=123456789, name="Fixture", is_bot=False):
        with self.lock:
            update_id = 100 + len(self.updates)
            self.updates.append({"update_id": update_id, "message": {
                "chat":{"id":chat,"type":"supergroup","title":"Synthetic"},
                "message_id":update_id, "from":{"id":actor,"first_name":name,"is_bot":is_bot},
                "text":text}})
    def handler(self):
        api = self
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self): self.handle_api()
            def do_POST(self): self.handle_api()
            def handle_api(self):
                split = urlsplit(self.path)
                parts = split.path.split("/")
                if len(parts) != 3 or parts[1] != f"bot{TOKEN}":
                    self.send_error(404); return
                method = parts[2]
                raw = self.rfile.read(int(self.headers.get("Content-Length","0")))
                params = json.loads(raw) if raw else {}
                with api.lock:
                    api.calls.append(method)
                    if method == "getMe":
                        result = {"id":BOT,"first_name":"Synthetic","username":"fixture_bot","is_bot":True}
                    elif method == "deleteWebhook":
                        result = True
                    elif method == "getUpdates":
                        offset = int(parse_qs(split.query).get("offset", ["-1"])[0])
                        result = [u for u in api.updates if u["update_id"] >= offset]
                    elif method == "sendMessage":
                        assert params["chat_id"] == GROUP, "unexpected destination"
                        api.sent.append(params)
                        api.next_message += 1
                        result = {"message_id":api.next_message,"chat":{"id":GROUP,"type":"supergroup"},"from":{"id":BOT,"first_name":"Synthetic"},"text":params["text"]}
                    else:
                        self.send_error(404); return
                if method == "getUpdates" and not result: time.sleep(0.15)
                encoded = json.dumps({"ok":True,"result":result}, ensure_ascii=False).encode()
                try:
                    self.send_response(200)
                    self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length",str(len(encoded)))
                    self.end_headers(); self.wfile.write(encoded)
                except (BrokenPipeError,ConnectionResetError):
                    pass
        return Handler

def suite_round_trip(api, data_dir, outbound_expectations=None):
    """Actual Suite Router/GroupAdapter, synthetic Telegram/CrossTalk peers.

    The actual TGBridge plugin's HTTP payload is fed to Suite's Bot API
    transport fixture; the actual Suite send payload is returned as a
    Telegram update to the real plugin's polling HTTP endpoint.
    """
    sys.path.insert(0, str(ROOT.parent.parent))
    from skyski_msn.core import Router
    from skyski_msn.telegram import TelegramBot, GroupAdapter
    outbound_expectations = {OUTBOUND: None} if outbound_expectations is None else dict(outbound_expectations)
    assert outbound_expectations
    own = 876543210
    update_batch = []
    sent = []
    def request(method, params, timeout):
        if method == "getMe":
            result = {"id":own,"is_bot":True,"can_read_all_group_messages":True}
        elif method == "getWebhookInfo":result = {"url":""}
        elif method == "getChat":
            result = {"id":params["chat_id"],"type":"supergroup"}
        elif method == "getChatMember":
            result = {"user":{"id":own},"status":"member"}
        elif method == "getUpdates":result = update_batch
        elif method == "sendMessage":
            assert params["chat_id"]==GROUP
            sent.append(params)
            api.message(GROUP,params["text"],actor=own,name="SuiteFixture",is_bot=True)
            result = {"message_id":301,"chat":{"id":GROUP,"type":"supergroup"}}
        else:raise AssertionError(method)
        return 200,json.dumps({"ok":True,"result":result}).encode()
    data_dir.mkdir(mode=0o700)
    router = Router(data_dir/"bridge.sqlite")
    try:
        router.save_room("fixture","Fixture",GROUP)
        router.register_contact("fixture@example.invalid","MSNFixture",eligible=True,online=True)
        router.receive_msn("join","fixture@example.invalid","/join fixture")
        delivery=router.claim("msn");router.finish(delivery.id,"sent")
        bot=TelegramBot(f"{own}:synthetic",own,bridge_bot_ids=[BOT],request=request)
        bot.preflight([GROUP]);adapter=GroupAdapter(bot,router)
        with api.lock:
            for i,(marker,expected) in enumerate(outbound_expectations.items(),1):
                messages = [m["text"] for m in api.sent if marker in m["text"]]
                assert len(messages)==1
                source=messages[0]
                if expected is not None: assert expected in source
                update_batch.append({"update_id":i,"message":{"message_id":200+i,
                    "chat":{"id":GROUP,"type":"supergroup"},"from":{"id":BOT,"is_bot":True,"first_name":"TGBridge"},
                    "text":source}})
        assert adapter.poll_once()==len(outbound_expectations)
        rows=router.admin_history("room","fixture")
        for marker,expected in outbound_expectations.items():
            matches=[row for row in rows if marker in row["body"]]
            assert len(matches)==1 and matches[0]["source"]=="minecraft-relay"
            if expected is not None: assert expected in matches[0]["body"]
        observed=set()
        for _ in outbound_expectations:
            delivery=router.claim("msn");assert delivery
            matches=[marker for marker in outbound_expectations if marker in delivery.body]
            assert len(matches)==1 and matches[0] not in observed
            marker=matches[0];observed.add(marker)
            expected=outbound_expectations[marker]
            if expected is not None: assert expected in delivery.body
            router.finish(delivery.id,"sent")
        assert observed==set(outbound_expectations)
        assert adapter.poll_once()==0 and router.claim("telegram") is None
        assert router.claim("msn") is None
        router.receive_msn("msn-reply","fixture@example.invalid",INBOUND)
        assert adapter.send_one() and len(sent)==1 and INBOUND in sent[0]["text"]
        assert not adapter.send_one()
    finally:
        router.close()


def wait_for(predicate, process, seconds, desc):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate(): return
        if process.poll() is not None: raise RuntimeError(f"{desc}: server exited {process.returncode}")
        time.sleep(.2)
    raise RuntimeError(f"Timed out: {desc}")

def select_port(dist):
    folder=dist / "spigot" if (dist / "spigot").is_dir() else dist
    jars=sorted(folder.glob("tgbridge-0.9.14-skyski-spigot.*.jar"))
    if len(jars)!=1: raise ValueError("Require exactly one Spigot TGBridge port in the distribution")
    return jars[0],folder / "KotlinMC-2.2.20.jar"


VERSION_TEMPLATE = "<b>[<username>]</b> [<hzlvps_client_version>|<hzlvps_client_protocol>|<hzlvps_server_version>] <text>"
UNKNOWN_VERSION = "unknown|unknown|unknown"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spigot",type=Path,required=True)
    parser.add_argument("--java",type=Path,required=True)
    parser.add_argument("--dist",type=Path,required=True)
    parser.add_argument("--eula-accepted",action="store_true",help="Explicit opt-in for THIS temporary test")
    parser.add_argument("--player-fixture",action="store_true",help="Run loopback-only offline 26.4 protocol client; no identity proof")
    parser.add_argument("--evidence",type=Path,required=True,help="Write server output and result summary here")
    parser.add_argument("--version-template", action="store_true",
                        help="Use all three tags, deliberately without PAPI; requires player fixture")
    args = parser.parse_args()
    if not args.eula_accepted: parser.error("Explicit EULA consent required for this run")
    if args.version_template and not args.player_fixture: parser.error("--version-template requires --player-fixture")
    evidence = args.evidence.resolve(); evidence.mkdir(parents=True, exist_ok=True)
    log = evidence / "server.log"
    api = FakeAPI()
    fixture = http.server.ThreadingHTTPServer(("127.0.0.1",0),api.handler())
    threading.Thread(target=fixture.serve_forever,daemon=True).start()
    with tempfile.TemporaryDirectory(prefix="skyski-spigot-") as directory:
        server = Path(directory)
        plug = server / "plugins"; plug.mkdir()
        # Current builds isolate both platform packages; accept the historical
        # flat Spigot distribution as well for replaying prior evidence.
        port_jar,kotlin_jar=select_port(args.dist)
        shutil.copyfile(port_jar, plug / "tgbridge.jar")
        shutil.copyfile(kotlin_jar, plug / "KotlinMC.jar")
        template=VERSION_TEMPLATE if args.version_template else "<b>[<username>]</b> <text>"
        config = plug / "tgbridge"; config.mkdir()
        config.joinpath("config.yml").write_text(f'''botToken: "{TOKEN}"
chats:
  - name: global
    isDefault: true
    chatId: {GROUP}
    minecraftFormat: "<aqua><sender></aqua>: <text>"
    telegramFormat: "{template}"
events:
  enableStartMessages: false
  enableStopMessages: false
  joinMessages: "false"
  enableLeaveMessages: false
advanced:
  botApiUrl: "http://127.0.0.1:{fixture.server_port}"
version: 4
''',encoding="utf-8")
        with socket.socket() as s:
            s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
        (server/"eula.txt").write_text("eula=true\n")
        offline = args.player_fixture
        if offline:
            from client_fixture import offline_uuid, USERNAME
            (server/"whitelist.json").write_text(json.dumps([{"uuid":str(offline_uuid()),"name":USERNAME}]))
        # Offline mode ONLY tests chat transport for a loopback protocol fixture.
        # No identity/security claim is made from its unverified player UUID.
        (server/"server.properties").write_text(f"""server-ip=127.0.0.1
server-port={port}
online-mode={str(not offline).lower()}
enforce-secure-profile={str(not offline).lower()}
enable-rcon=false
enable-query=false
network-compression-threshold=-1
view-distance=3
simulation-distance=3
max-players=2
white-list=true
enforce-whitelist=true
level-type=minecraft:flat
""")
        with log.open("w",encoding="utf-8") as stdout:
            proc = subprocess.Popen([str(args.java.resolve()),"-Xms512M","-Xmx2G","-jar",str(args.spigot.resolve()),"nogui"],
                                    cwd=server,stdin=subprocess.PIPE,stdout=stdout,stderr=subprocess.STDOUT,text=True)
            client = None
            output = lambda: log.read_text(encoding="utf-8",errors="replace")
            try:
                wait_for(lambda: "Done (" in output() and "pollTask started" in output(),proc,120,"Spigot and TGBridge bot polling")
                assert "Disabling tgbridge" not in output()
                assert "Spigot 26.4 platform adapter registered" in output()
                print("PASS actual Spigot + TGBridge loaded and polling",flush=True)
                proc.stdin.write("tgbridge send plain global CONSOLE_TO_TG_264\n"); proc.stdin.flush()
                wait_for(lambda: any("CONSOLE_TO_TG_264" in m["text"] for m in api.sent),proc,20,"console to Telegram")
                print("PASS real tgbridge send command -> local Bot API",flush=True)
                if offline:
                    client_log = evidence / "client.log"
                    with client_log.open("w",encoding="utf-8") as stream:
                        client = subprocess.Popen([os.sys.executable,str(ROOT/"client_fixture.py"),str(port)],stdout=stream,stderr=subprocess.STDOUT)
                        def joined():
                            if client.poll() is not None:
                                raise RuntimeError("client exited: " + client_log.read_text(errors="replace")[-1000:])
                            return "PLAYER_JOINED" in client_log.read_text(errors="replace")
                        wait_for(joined,proc,35,"local protocol client join")
                        wait_for(lambda: any(OUTBOUND in m["text"] for m in api.sent),proc,25,"player chat to Telegram")
                        print("PASS real player chat event -> local Bot API",flush=True)
                        api.message(OTHER,WRONG)
                        suite_round_trip(api, server/"suite-fixture",
                                         {OUTBOUND: UNKNOWN_VERSION} if args.version_template else None)
                        if args.version_template:
                            print("PASS missing PAPI: exact unknown triple preserved into actual Suite MSN outbox",flush=True)
                        print("PASS actual Suite Router/GroupAdapter both directions through fixture",flush=True)
                        assert client.wait(timeout=42)==0, "Minecraft protocol fixture failed"
                        assert "PLAYER_RECEIVED_TG 1" in client_log.read_text(errors="replace")
                        print("PASS local Telegram update -> real in-game system chat",flush=True)
                else:
                    api.message(OTHER,WRONG)
                    api.message(GROUP,INBOUND)
                    wait_for(lambda: INBOUND in output(),proc,25,"Telegram to real Spigot console")
                wait_for(lambda: INBOUND in output(),proc,10,"Telegram to server console")
                time.sleep(1)
                assert WRONG not in output()
                assert not any(INBOUND in m["text"] for m in api.sent), "Telegram reflected back"
                assert sum(OUTBOUND in m["text"] for m in api.sent)==int(offline)
                assert sum("CONSOLE_TO_TG_264" in m["text"] for m in api.sent)==1
                print("PASS wrong group dropped; no reflection or duplicate sends",flush=True)
                (evidence/"result.json").write_text(json.dumps({
                    "spigot_and_plugin":"pass","console_to_telegram_fixture":"pass",
                    "telegram_fixture_to_console":"pass","offline_protocol_player":offline,
                    "player_chat_round_trip":"pass" if offline else "not_run",
                    "suite_router_round_trip":"pass" if offline else "not_run",
                    "wrong_group_and_no_echo":"pass","real_telegram":"not_run","trusted_uuid":"not_run",
                    "missing_papi_unknown":"pass" if args.version_template else "not_run",
                    "calls":api.calls},indent=2))
            finally:
                if client is not None and client.poll() is None: client.terminate(); client.wait(timeout=10)
                if proc.poll() is None:
                    proc.stdin.write("stop\n"); proc.stdin.flush()
                    try: proc.wait(timeout=30)
                    except subprocess.TimeoutExpired: proc.kill(); proc.wait()
                fixture.shutdown()
                fixture.server_close()
                if proc.returncode != 0: raise RuntimeError(f"Spigot exit: {proc.returncode}")
                assert "Stopping server" in output(), "Server did not stop cleanly"
                assert "TGBridge core shutdown failed" not in output()
if __name__ == "__main__":
    main()
