"""Real Nginx HTTPS, Console MFA, Email SSO, MSN admin gateway; disposable state.
No external MSN/Telegram, mail or AI transport. Requires nginx, openssl, Chromium.
"""
from pathlib import Path
import base64,hashlib,json,os,secrets,subprocess,sys,tempfile,time
from threading import Thread
import httpx
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"apps"/name) for name in ("console","email","msn")]
sys.path.insert(0,str(ROOT/"apps/email/tests"))
from console import Store,create_app
from deploy.render_nginx import render
from sso_ports import reserve_listener,start
from skyski_msn.core import Router
from skyski_msn.web import AdminServer

D="suite.test"
C,E,M=(f"https://{name}.{D}" for name in ("console","email","msn"))
PASS="synthetic-integration-password-12345"

def login(page,user,code):
    page.locator('#username').fill(user);page.locator('#password').fill(PASS)
    page.get_by_role('button',name='继续',exact=True).click()
    expect(page.locator('#factor-form')).to_be_visible()
    page.locator('#code').fill(code);page.get_by_role('button',name='验证并登录',exact=True).click()

def request(page,path,body=None,headers=None):
    return page.evaluate("""async ({path,body,headers})=>{
      const r=await fetch(path,{method:body===null?'GET':'POST',redirect:'manual',
          headers:{'Content-Type':'application/json','X-Inbox-Request':'1','X-Skyski-Request':'1',...headers},
          body:body===null?undefined:JSON.stringify(body)});
      return {status:r.status,type:r.type,data:await r.json().catch(()=>null)};
    }""",dict(path=path,body=body,headers=headers or {}))

def main():
    with tempfile.TemporaryDirectory(prefix="suite-next-") as tmp, reserve_listener() as cl, reserve_listener() as el, reserve_listener() as nl:
        d=Path(tmp);d.chmod(0o755)
        proxy,ep,mp=(secrets.token_urlsafe(32) for _ in range(3))
        store=Store(d/"console",D,proxy)
        _,owner=store.provision("owner01",PASS,"admin")
        _,member=store.provision("member01",PASS)
        with store.db() as c:
            c.execute("INSERT INTO services VALUES(?,?,?,?,?)",("email."+D,"Email","Test",1,0))
            c.execute("INSERT INTO services VALUES(?,?,?,?,?)",("msn."+D,"MSN","Test",1,1))
            c.execute("INSERT INTO grants SELECT id,'email."+D+"' FROM users WHERE role='member'")
            # Intentionally grant a member access to this service in Console:
            # the independent MSN admin subject boundary must still reject them.
            c.execute("INSERT INTO grants SELECT id,'msn."+D+"' FROM users WHERE role='member'")
            users={x["name"]:dict(x) for x in c.execute("SELECT u.id,u.name,i.subject FROM users u JOIN user_subjects i ON i.uid=u.id")}
        owner_subject=users["owner01"]["subject"]
        os.environ.update(DATA_DIR=str(d/"email"),PUBLIC_URL=E,INBOX_MFA_MODE="sso",
            SKYSKI_EMAIL_GATEWAY_KEY=ep,SKYSKI_SSO_BINDINGS=json.dumps({owner_subject:1,users["member01"]["subject"]:2}),
            AI_MODE="off",WEB_PUSH_ENABLED="false",GMAIL_CLIENT_ID="",GMAIL_CLIENT_SECRET="",
            OUTLOOK_CLIENT_ID="",OUTLOOK_CLIENT_SECRET="")
        import app as mail
        mail.init()
        with mail.db() as c:
            mail.add_user(c,"mail-owner",secrets.token_urlsafe(32),"admin")
            mail.add_user(c,"mail-member",secrets.token_urlsafe(32),"agent")
        # Nginx can traverse the test root; MSN's state directory must remain private.
        router=Router(d/"msn"/"msn.sqlite")
        msn=AdminServer(router,None,0,gateway_host="msn."+D,gateway_key=mp,admin_subject=owner_subject)
        thread=Thread(target=msn.serve_forever,daemon=True);thread.start()
        cp,ep_port,np=(s.getsockname()[1] for s in (cl,el,nl))
        servers=[];nginx=None
        try:
            servers.extend([start(create_app(store),cl),start(mail.app,el)])
            subprocess.run(["openssl","req","-x509","-nodes","-newkey","rsa:2048","-days","1","-subj","/CN=console."+D,
                            "-addext",f"subjectAltName=DNS:console.{D},DNS:email.{D},DNS:msn.{D}",
                            "-keyout",str(d/"tls.key"),"-out",str(d/"tls.crt")],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            cert=x509.load_pem_x509_certificate((d/"tls.crt").read_bytes())
            spki=base64.b64encode(hashlib.sha256(cert.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)).digest()).decode()
            config=render(D,proxy,str(d/"tls.crt"),str(d/"tls.key"),
                {"email."+D:f"127.0.0.1:{ep_port}","msn."+D:f"127.0.0.1:{msn.server_port}"},
                cp,listen=f"127.0.0.1:{np} ssl",email_gateway_key=ep,msn_gateway_key=mp)
            conf=d/"nginx.conf";conf.write_text(f"pid {d}/nginx.pid; error_log {d}/error.log; events {{ worker_connections 128; }} http {{ access_log off; {config} }}")
            nl.close()
            subprocess.run(["nginx","-t","-c",str(conf),"-p",str(d)],check=True)
            nginx=subprocess.Popen(["nginx","-c",str(conf),"-p",str(d),"-g","daemon off;"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            time.sleep(.4);assert nginx.poll() is None
            with httpx.Client(trust_env=False) as h:
                assert h.get(f"http://127.0.0.1:{msn.server_port}/api/status",headers={"Host":"msn."+D,"X-Skyski-Subject":owner_subject,"X-Skyski-Request":"1"}).status_code==403
            with sync_playwright() as p:
                browser=p.chromium.launch(args=["--no-sandbox","--no-proxy-server",f"--host-resolver-rules=MAP *.{D} 127.0.0.1:{np}",f"--ignore-certificate-errors-spki-list={spki}"])
                def context():
                    ctx=browser.new_context()
                    ctx.route("**/*",lambda route: route.continue_() if route.request.url.startswith((C+"/",E+"/",M+"/")) else route.abort())
                    return ctx
                ctx=context();page=ctx.new_page();page.goto(M);assert page.url.startswith(C+"/enter?")
                login(page,"owner01",owner[0]);page.wait_for_url(M+"/",timeout=15000)
                expect(page.locator("#workspace")).to_be_visible()
                status=request(page,"/api/status")
                assert status["status"]==200 and status["data"]["console"]=="gateway_authenticated" and status["data"]["crosstalk"]=="not_connected"
                assert request(page,"/api/room",dict(key="synthetic",name="Test room",chat=-100,mode="public",enabled=True,replay_seconds=0,replay_limit=0))["status"]==200
                page.goto(E);page.wait_for_url(E+"/");expect(page.locator("#workspace")).to_be_visible()
                assert request(page,"/api/me")["data"]["role"]=="admin"
                assert request(page,"/api/im/status")["status"]==404
                stranger=context();sp=stranger.new_page();sp.goto(E);login(sp,"member01",member[0]);sp.wait_for_url(E+"/")
                expect(sp.locator("#workspace")).to_be_visible();assert request(sp,"/api/me")["data"]["role"]=="agent"
                response=sp.goto(M);assert response.status==403
                assert request(sp,"/api/status",headers={"X-Skyski-Subject":owner_subject,"X-Skyski-MSN-Gateway":"forged"})["status"]==403
                # Console service deactivation must revoke access on the next request.
                page.goto(M);expect(page.locator("#workspace")).to_be_visible()
                with store.db() as c:c.execute("UPDATE services SET active=0 WHERE host=?",("msn."+D,))
                result=request(page,"/api/status");assert result["status"] in (401,403) or result["type"]=="opaqueredirect"
                browser.close()
            print("PASS: Console MFA, owner MSN room mutation, Email SSO, member denial/spoof rejection and service deactivation; no external transports.")
        finally:
            if nginx is not None:nginx.terminate();nginx.wait(timeout=10)
            msn.shutdown();thread.join(5);msn.server_close();router.close()
            mail.STOP.set()
            for service in reversed(servers):
                service[0].should_exit=True
                service[1].join(20)

if __name__=="__main__":main()
