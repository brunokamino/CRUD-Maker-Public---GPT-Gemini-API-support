"""CRUD Maker Starter. O modo padrão não usa internet."""
import argparse
import hashlib
import getpass
import shutil
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request

from tools.schema import validate
from tools.targets import render, TARGETS
from tools.credential_guard import reject_secrets

ROOT = Path(__file__).resolve().parent
if ROOT.name == "starter" and not (ROOT / "blueprints").is_dir():
    ROOT = ROOT.parent


def load(path):
    if path.stat().st_size > 131072:
        raise ValueError("Modelo muito grande")
    return validate(json.loads(path.read_text(encoding="utf-8-sig")))


def local_env():
    return {k:v for k,v in os.environ.items() if k.upper() in
            {"HOME","PATH","USERPROFILE","SYSTEMROOT","LANG","TEMP","TMP","WINDIR",
             "LOCALAPPDATA","APPDATA","PATHEXT","XDG_CONFIG_HOME"}}


def codex(instruction):
    executable = shutil.which("codex")
    if not executable:
        raise ValueError("Instale o Codex CLI e use codex login")
    with tempfile.TemporaryDirectory() as folder:
        options = dict(cwd=folder,env=local_env(),capture_output=True,timeout=180,check=True)
        login = subprocess.run([executable,"login","status"],**options)
        if b"chatgpt" not in (login.stdout+login.stderr).lower():
            raise ValueError("Use codex login e escolha ChatGPT")
        output = Path(folder)/"resposta.json"
        subprocess.run([executable,"exec","--ephemeral","--sandbox","read-only",
                        "--ignore-user-config","--skip-git-repo-check","-c","features.shell_tool=false",
                        "-c",'forced_login_method="chatgpt"',"-o",str(output),"-"],
                       input=instruction.encode(), **options)
        return load(output)


def gemini(instruction):
    key = os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("GEMINI_MODEL", "")
    if not model and sys.stdin.isatty():
        model = input("Nome do modelo Gemini disponível na sua conta: ").strip()
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", model):
        raise ValueError("Defina GEMINI_MODEL")
    if not key and sys.stdin.isatty():
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            key = getpass.getpass("Chave Gemini (oculta, apenas para esta execução): ")
    if not key:
        raise ValueError("Defina GEMINI_API_KEY")
    payload = {"contents":[{"parts":[{"text":instruction}]}],
               "generationConfig":{"responseMimeType":"application/json","maxOutputTokens":4096}}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                headers={"Content-Type":"application/json"})
    req.add_unredirected_header("x-goog-api-key", key)
    opener = urllib.request.build_opener(urllib.request.HTTPRedirectHandler())
    with opener.open(req, timeout=45) as response:
        answer = json.load(response)["candidates"][0]["content"]["parts"][0]["text"]
    return validate(json.loads(answer))


def build(spec, out, target):
    out.mkdir(parents=True, exist_ok=False)
    render(spec, out, target)
    (out / "blueprint.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf8")


def verify():
    with tempfile.TemporaryDirectory() as work:
        for file in sorted((ROOT / "blueprints").glob("*.json")):
            spec = load(file)
            for target in TARGETS:
                out = Path(work) / file.stem / target
                build(spec, out, target)
                if not (out / "index.html").is_file() or load(out / "blueprint.json") != spec:
                    raise ValueError("Geração incompleta")
                if target == "python":
                    compile((out / "app.py").read_text(encoding="utf8"), "app.py", "exec")
            print(file.name, "OK em", len(TARGETS), "destinos")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("arquivo", type=Path, nargs="?", default=ROOT / "blueprints/catalogo.json")
    parser.add_argument("--destino", choices=TARGETS, default=os.getenv("CRUD_TARGET","python"))
    parser.add_argument("--testar", action="store_true")
    parser.add_argument("--chatgpt", action="store_true", help="Usar Codex CLI com login ChatGPT")
    parser.add_argument("--gemini", action="store_true")
    parser.add_argument("--gerar", action="store_true", help="Gerar sem iniciar o servidor")
    parser.add_argument("--porta", type=int, default=8000)
    args = parser.parse_args()
    if args.testar:
        verify()
        return
    if args.destino not in TARGETS or not 1 <= args.porta <= 65535:
        parser.error("Destino ou porta inválidos")
    spec = load(args.arquivo)
    if args.chatgpt or args.gemini:
        prompt = input("Descreva o cadastro com dados fictícios. Não informe segredos.\n").strip()
        reject_secrets(prompt)
        if not 1 <= len(prompt) <= 2000:
            parser.error("Descreva o cadastro em até 2000 caracteres")
        instruction = ("Adapte este modelo ao pedido. Devolva somente JSON com as mesmas chaves. "
                       "Tipos text, email, date, integer, number. Identificadores simples em minúsculas. "
                       "Não inclua campos de senha, segredos ou código.\n" + json.dumps(spec) + "\n" + prompt)
        if args.chatgpt:
            spec = codex(instruction)
        if args.gemini:
            if args.chatgpt:
                instruction = ("Confira se o cadastro atende ao pedido, corrija eventuais divergências e "
                               "devolva o JSON completo.\n"+instruction+"\nProposta: "+json.dumps(spec))
            spec = gemini(instruction)
    tag = hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()[:12]
    out = ROOT / "dist" / (spec["name"]+"-"+tag) / args.destino
    if not out.exists():
        build(spec, out, args.destino)
    elif load(out/"blueprint.json") != spec:
        raise ValueError("Saída existente divergente. Use uma pasta limpa.")
    print("Projeto em", out, flush=True)
    if args.gerar or args.destino != "python":
        print("Consulte o README.md da pasta gerada.")
        return
    env = local_env()
    subprocess.run([sys.executable,"-E","-s","app.py","--port",str(args.porta)],
                   cwd=out,env=env,check=True)


def cli():
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError, EOFError, getpass.GetPassWarning, OSError, KeyError, IndexError, TypeError, RecursionError, subprocess.SubprocessError):
        sys.exit("Falha. Confira o formato do modelo, a pasta de saída e a configuração escolhida.")


if __name__ == "__main__":
    cli()
