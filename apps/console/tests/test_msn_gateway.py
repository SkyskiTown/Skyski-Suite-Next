"""Proxy renderer contract: trusted MSN proof only on the intended virtual host."""
import pytest
from deploy.render_nginx import render

PROXY="p"*48
MSN_KEY="m"*48
MAIL_KEY="e"*48
SERVICES={"msn.suite.example":"127.0.0.1:8776","email.suite.example":"127.0.0.1:8080"}

def conf(**kwargs):
    return render("suite.example",PROXY,"/test/cert.crt","/test/cert.key",SERVICES,**kwargs)

def test_msn_gateway_proof_is_host_scoped_and_uses_console_subject():
    cfg=conf(msn_gateway_key=MSN_KEY,email_gateway_key=MAIL_KEY)
    msn,mail=cfg.split("server_name msn.suite.example;",1)[1].split("server_name email.suite.example;",1)
    assert 'proxy_set_header X-Skyski-MSN-Gateway "'+MSN_KEY+'";' in msn
    assert "proxy_set_header X-Skyski-Subject \"$skyski_subject\";" in msn
    assert "auth_request /_skyski/check;" in msn
    assert "proxy_set_header X-Skyski-Request $http_x_skyski_request;" in msn
    assert 'proxy_set_header X-Skyski-MSN-Gateway "";' in mail
    assert MSN_KEY not in mail
    assert 'proxy_set_header X-Skyski-Request "";' in mail

def test_msn_gateway_fails_closed_for_duplicate_or_bad_keys():
    for key in (PROXY,MAIL_KEY,"short"):
        with pytest.raises(ValueError):conf(msn_gateway_key=key,email_gateway_key=MAIL_KEY)
    assert MSN_KEY not in conf()
