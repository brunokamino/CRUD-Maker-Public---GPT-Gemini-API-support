"""Adaptadores de saída. Os identificadores já foram validados pelo maker."""
import hashlib
import json
from pathlib import Path
import struct
import zlib

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
TARGETS = ("python", "html", "mobile", "php", "java", "csharp")
COMMAND = {
    "html": "python3 -m http.server 8000 --bind 127.0.0.1",
    "mobile": "python3 -m http.server 8000 --bind 127.0.0.1",
    "php": "php -S 127.0.0.1:8000 router.php",
    "java": "java Main.java",
    "csharp": "dotnet run --project Crud.csproj",
}
REQUIRE = {
    "php": "PHP 8.2+ com PDO SQLite",
    "java": "JDK 17+ com suporte a execução de fontes",
    "csharp": ".NET SDK 8 com ASP.NET Core",
    "mobile": "navegador com suporte a PWA e armazenamento local",
    "html": "navegador com armazenamento local",
}


def icon(n):
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    rows = bytearray()
    for y in range(n):
        rows.append(0)
        for x in range(n):
            bar = n//4 < x < 3*n//4 and any(abs(y-i*n//6) < n//24 for i in (2, 3, 4))
            rows.extend((253, 250, 230) if bar else (7, 101, 86))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def render(spec, out, target, parts=()):
    if "features" in spec:
        raise ValueError("Gere funcionalidades novas pelo fluxo de revisão")
    def read(path):
        return (TEMPLATES / path).read_text(encoding="utf-8")
    def save(name, value):
        (out / name).write_text(value, encoding="utf-8")
    html = read("index.html")
    if target == "python":
        app = read("app.py")
        if "access" in parts:
            save("access.py", read("components/access.py"))
            app = "from access import authorize\n" + app.replace(
                '        if verb == "GET" and path == "/api":',
                '        if not authorize(self):\n            return\n        if verb == "GET" and path == "/api":')
            html = html.replace("<script>", "<script>\n" + read("components/access.js"))
            html = html.replace("api('').then", "pair().then").replace(
                "headers:{'Content-Type'", "headers:{'X-Session':session,'Content-Type'")
            html = html.replace("</style>", ".readonly td:last-child{display:none}</style>")
        widgets = [("dashboard", "dashboard"), ("csv", "export")]
        selected = [(key, file) for key, file in widgets if key in parts]
        if selected:
            html = html.replace('<h2 id="count">', '<div id="widgets"></div><h2 id="count">')
            html = html.replace("</style>", "#widgets{display:flex;flex-wrap:wrap;gap:18px;"
                                "align-items:center;margin-bottom:1rem;color:#076556}</style>")
            html = html.replace("<script>", "<script>\n" + "".join(
                read(f"components/{file}.js") for _, file in selected))
            calls = "".join(f"  {key}($('#widgets'),fields,rows);\n" for key, _ in selected)
            html = html.replace("  const rows = await api(path);",
                                "  $('#widgets').replaceChildren();\n  const rows = await api(path);")
            html = html.replace("  $('#count').textContent", calls+"  $('#count').textContent")
        save("app.py", app)
        save("credential_guard.py", Path(__file__).with_name("credential_guard.py").read_text(encoding="utf8"))
        save("README.md", read("README.md"))
    else:
        save("README.md", f"# Protótipo {target}\n\nRequer {REQUIRE[target]}. Na pasta gerada, "
             f"execute `{COMMAND[target]}`. Abra http://127.0.0.1:8000. "
             "Use somente dados fictícios em ambiente local. Sem login, backup ou migrações. "
             "HTML e mobile armazenam dados no navegador. Instalação e cache offline da PWA "
             "exigem localhost ou HTTPS e uma primeira visita conectada.\n")
    if target in ("html", "mobile"):
        # JSON embutido como dados, inclusive quando um rótulo contém </script>.
        raw = json.dumps(spec, ensure_ascii=True).replace("<", "\\u003c")
        inline = "const schema = " + raw + ";\n" + read("web/storage.js")
        start = html.index("/* API_START */")
        end = html.index("/* API_END */", start) + len("/* API_END */")
        html = html[:start] + inline + html[end:]
        if target == "mobile":
            html = html.replace("<title>", '<link rel="manifest" href="./manifest.webmanifest">'
                                '<meta name="theme-color" content="#076556"><title>', 1)
            html = html.replace("</script>", "if ('serviceWorker' in navigator) "
                                "navigator.serviceWorker.register('./sw.js').catch(report);\n</script>", 1)
            icons = []
            for n in (192, 512):
                filename = f"icon-{n}.png"
                (out / filename).write_bytes(icon(n))
                icons.append({"src": filename, "sizes": f"{n}x{n}", "type": "image/png"})
            manifest = json.dumps({"name": spec["title"], "short_name": spec["title"][:12],
                                   "start_url": "./", "scope": "./", "display": "standalone",
                                   "theme_color": "#076556", "background_color": "#f3f6f5", "icons": icons})
            save("manifest.webmanifest", manifest)
            version = hashlib.sha256((html + manifest + read("web/sw.js")).encode()).hexdigest()
            save("sw.js", read("web/sw.js").replace("__VERSION__", version))
    elif target == "php":
        save("router.php", read("php/router.php"))
    elif target == "csharp":
        for file in ("Program.cs", "Crud.csproj"):
            save(file, read("csharp/" + file))
    elif target == "java":
        entries = []
        for entity in spec["entities"]:
            rules = [f'new Field("{f["name"]}","{f["type"]}",{str(f["required"]).lower()})'
                     for f in entity["fields"]]
            entries.append(f'Map.entry("{entity["name"]}",List.of({",".join(rules)}))')
        save("Main.java", read("java/Main.java").replace("/* FIELDS */", ",\n        ".join(entries)))
        html = html.replace("headers:{'Content-Type':'application/json'},body:JSON.stringify(data)",
                            "body:data ? new URLSearchParams(Object.entries(data).filter(([,v])=>v!=null)) : undefined")
    save("index.html", html)
