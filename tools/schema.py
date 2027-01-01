"""Contrato compartilhado de modelos CRUD."""
import re
if __package__:
    from .credential_guard import reject_secrets
else:
    from credential_guard import reject_secrets


TYPES = ("text", "email", "number", "integer", "date")
IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,39}")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def item(obj, keys, label):
    check(isinstance(obj, dict) and set(obj) == set(keys.split()), "Chaves inválidas")
    name = obj["name"]
    check(isinstance(name, str) and IDENTIFIER.fullmatch(name), "Identificador inválido")
    reject_secrets(name)
    check(name not in ("id", "constructor", "prototype"), "Nome reservado")
    text = obj[label]
    check(isinstance(text, str) and text.strip() and text.isprintable()
          and len(text) <= 100, "Rótulo inválido")
    reject_secrets(text)


def group(rows, maximum):
    check(isinstance(rows, list) and 1 <= len(rows) <= maximum, "Quantidade inválida")
    seen = set()
    for row in rows:
        yield row
        check(row["name"] not in seen, "Identificador duplicado")
        seen.add(row["name"])


def validate(spec, *, allow_features=False):
    extra = isinstance(spec, dict) and "features" in spec
    check(not extra or allow_features, "Funcionalidades exigem testes e revisão")
    item(spec, "version name title entities" + (" features" if extra else ""), "title")
    check(type(spec["version"]) is int and spec["version"] == 1, "Versão inválida")
    for entity in group(spec["entities"], 12):
        item(entity, "name label fields", "label")
        for field in group(entity["fields"], 30):
            item(field, "name label type required", "label")
            check(field["type"] in TYPES and type(field["required"]) is bool,
                  "Tipo ou obrigatoriedade inválidos")
    return spec
