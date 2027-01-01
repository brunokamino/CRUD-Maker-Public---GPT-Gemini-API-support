"""Barreiras preventivas para protótipos que não implementam autenticação."""
import re
import unicodedata

LABEL = re.compile(
    r"senha|password|passwd|passphrase|passcode|pin(?:deacesso|bancario)?$|"
    r"chavedeapi|chaveapi|apikey|privatekey|chaveprivada|credencia|secret|"
    r"token|verificationcode|codigodeverificacao|codigodeacesso|"
    r"^(?:pwd|otp|cvv|cvc|2fa|mfa|auth|login|acessobancario)$")
MATERIAL = re.compile(
    r"(?:AIza[\w-]{30,}|sk-[\w-]{20,}|gh[pousr]_[\w-]{20,}|github_pat_[\w-]{20,}|"
    r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|Bearer\s+[\w.~-]{12,}|"
    r"(?:password|passwd|senha|secret|api[_ -]?key|token)\s*['\"]?\s*[:=]\s*['\"]?[^\s'\"{}]{4,})",
    re.IGNORECASE)


def sensitive(text):
    normalized = unicodedata.normalize("NFKD", text).casefold()
    return bool(LABEL.search(re.sub("[^a-z0-9]", "", normalized)) or MATERIAL.search(text))


def reject_secrets(text):
    if sensitive(text):
        raise ValueError("Não inclua credenciais no protótipo")
