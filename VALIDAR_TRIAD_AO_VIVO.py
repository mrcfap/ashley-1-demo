"""Optional live smoke test, intentionally not run by pytest.

Use a test account, a running backend and explicit consent to the configured
provider. No keys or bearer tokens are written to files. Requests can incur
provider charges. Synthetic messages only. Sessions are removed at the end.
"""
import argparse
import getpass
import json
import urllib.error
import urllib.request
from urllib.parse import urlsplit

QUESTIONS = {
    "pt-BR": "Estamos preparando um protótipo. Sugiram duas ações diferentes, naturais e breves para melhorar a conversa.",
    "en-US": "We're preparing a prototype. Give two different, practical ideas in a friendly conversational style.",
    "es-ES": "Estamos preparando un prototipo. Propongan dos ideas distintas, prácticas y naturales.",
}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--confirm-live", action="store_true", help="Authorize actual model requests and possible charges.")
    args=parser.parse_args()
    if not args.confirm_live:
        parser.error("Use --confirm-live somente quando estiver pronto para consumir a API.")
    base=args.url.rstrip("/")
    u=urlsplit(base)
    if u.username or u.password or u.query or u.fragment or u.path or not (u.scheme=="https" or (u.scheme=="http" and u.hostname in ("127.0.0.1","localhost","::1"))):
        parser.error("URL deve ser HTTPS ou HTTP loopback, sem credenciais ou caminho.")
    token=getpass.getpass("Bearer token da conta de teste (não será salvo): ").strip()
    if not token:
        parser.error("Token necessário.")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a,**kw): return None
    opener=urllib.request.build_opener(NoRedirect())
    def request(method,path,data=None):
        body=json.dumps(data,ensure_ascii=False).encode() if data is not None else None
        req=urllib.request.Request(base+path,data=body,method=method,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with opener.open(req,timeout=120) as response:
            return json.load(response)
    failed=0
    for code,prompt in QUESTIONS.items():
        sid=None
        try:
            result=request("POST","/api/v1/triad/micd/converse",{"message":prompt,"language":code,"turns":2})
            sid=result.get("session_id")
            turns=result.get("turns",[])
            valid=([t.get("agent") for t in turns]==["Ashley","Ashen"]
                   and all(t.get("text") and t.get("language")==code and not t.get("status") for t in turns))
            print("\n",code,"OK (contrato)" if valid else "FALHA (contrato)")
            for turn in turns:
                print(turn.get("agent"),"|",turn.get("language"),"|",turn.get("model"),":",turn.get("text"))
            failed += not valid
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            failed+=1
            print(code,"FALHA",type(exc).__name__,getattr(exc,"code",""))
        finally:
            if sid:
                try: request("DELETE","/api/v1/triad/micd/converse/"+sid)
                except Exception: print("Aviso: exclusão da sessão não confirmada.")
    print("\nAvaliação humana necessária: naturalidade, coerência, idioma, complementaridade e áudio.")
    return 1 if failed else 0

if __name__=="__main__":
    raise SystemExit(main())
