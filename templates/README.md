# Protótipo local

Execute `python3 app.py` e abra http://127.0.0.1:8000. Use `--port 8080` para trocar a porta. Os dados ficam em `local.sqlite`.

Consulte o contrato em `GET /api`. Em `/api/<entidade>`, use GET para listar e POST para criar. Em `/api/<entidade>/<id>`, use PUT para substituir e DELETE para remover. Envie JSON com os nomes dos campos.

Use dados fictícios. O servidor local não oferece autenticação, migrações, isolamento de usuários ou garantias de produção. Não o exponha na rede.
