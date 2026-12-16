"""Confere se um pedido que chegou em /alexa veio mesmo da Amazon.

Como o túnel deixa a rota /alexa acessível pela internet, qualquer pessoa que
descobrir o endereço poderia mandar um pedido falso. A Amazon assina cada
pedido; aqui seguimos as regras oficiais para conferir essa assinatura:

1. O certificado tem que vir de https://s3.amazonaws.com/echo.api/...
2. O certificado tem que ser válido, emitido por uma autoridade confiável e
   feito para o nome echo-api.amazon.com
3. A assinatura (cabeçalho Signature-256) tem que bater com o corpo exato do pedido
4. O horário do pedido (timestamp) tem que ser de no máximo 150 segundos atrás
   (impede que alguém grave um pedido verdadeiro e reenvie depois)
"""

from __future__ import annotations

import base64
import binascii
import posixpath
import warnings
from datetime import datetime, timezone
from urllib.parse import urlsplit

import certifi
import httpx
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.x509.verification import PolicyBuilder, Store, VerificationError

NOME_CERTIFICADO = "echo-api.amazon.com"
TOLERANCIA_SEGUNDOS = 150

_cache_pem: dict[str, bytes] = {}
_raizes: Store | None = None


class AssinaturaInvalida(Exception):
    """O pedido não passou em alguma das conferências."""


def validar_url_certificado(url: str) -> None:
    partes = urlsplit(url or "")
    if partes.scheme.lower() != "https":
        raise AssinaturaInvalida("certificado fora de https")
    if (partes.hostname or "").lower() != "s3.amazonaws.com":
        raise AssinaturaInvalida("certificado fora de s3.amazonaws.com")
    if partes.port not in (None, 443):
        raise AssinaturaInvalida("porta do certificado diferente de 443")
    # normpath resolve truques como /echo.api/../outra-pasta
    if not posixpath.normpath(partes.path).startswith("/echo.api/"):
        raise AssinaturaInvalida("certificado fora da pasta /echo.api/")


def _raizes_confiaveis() -> Store:
    global _raizes
    if _raizes is None:
        with open(certifi.where(), "rb") as arq, warnings.catch_warnings():
            # Uma raiz antiga da lista do certifi tem número de série fora do padrão;
            # é só um aviso, a verificação continua valendo.
            warnings.simplefilter("ignore")
            _raizes = Store(x509.load_pem_x509_certificates(arq.read()))
    return _raizes


def verificar_cadeia(pem: bytes, raizes: Store) -> x509.Certificate:
    """Valida a cadeia (datas, autoridade, nome) e devolve o certificado final."""
    try:
        certs = x509.load_pem_x509_certificates(pem)
    except ValueError:
        raise AssinaturaInvalida("certificado ilegível") from None
    folha, intermediarios = certs[0], certs[1:]
    verificador = PolicyBuilder().store(raizes).build_server_verifier(
        x509.DNSName(NOME_CERTIFICADO)
    )
    try:
        verificador.verify(folha, intermediarios)
    except VerificationError as erro:
        raise AssinaturaInvalida(f"cadeia de certificado inválida: {erro}") from None
    return folha


def verificar_assinatura(folha: x509.Certificate, cabecalhos, corpo: bytes) -> None:
    assinatura_256 = cabecalhos.get("signature-256")
    assinatura_antiga = cabecalhos.get("signature")
    try:
        if assinatura_256:
            folha.public_key().verify(
                base64.b64decode(assinatura_256), corpo, padding.PKCS1v15(), hashes.SHA256()
            )
        elif assinatura_antiga:
            folha.public_key().verify(
                base64.b64decode(assinatura_antiga), corpo, padding.PKCS1v15(), hashes.SHA1()
            )
        else:
            raise AssinaturaInvalida("pedido sem assinatura")
    except (InvalidSignature, binascii.Error, ValueError):
        raise AssinaturaInvalida("assinatura não confere com o corpo") from None


def verificar_horario(timestamp: str, agora: datetime | None = None) -> None:
    try:
        quando = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
    except ValueError:
        raise AssinaturaInvalida("timestamp ilegível") from None
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=timezone.utc)
    agora = agora or datetime.now(timezone.utc)
    if abs((agora - quando).total_seconds()) > TOLERANCIA_SEGUNDOS:
        raise AssinaturaInvalida("pedido velho demais (mais de 150 s)")


async def _baixar_certificado(url: str) -> bytes:
    if url not in _cache_pem:
        try:
            async with httpx.AsyncClient(timeout=5) as cliente:
                resp = await cliente.get(url)
                resp.raise_for_status()
        except httpx.HTTPError:
            raise AssinaturaInvalida("não consegui baixar o certificado da Amazon") from None
        _cache_pem[url] = resp.content
    return _cache_pem[url]


async def verificar_pedido(cabecalhos, corpo: bytes, timestamp: str, raizes: Store | None = None) -> None:
    """Faz todas as conferências. Se algo falhar, levanta AssinaturaInvalida."""
    url = cabecalhos.get("signaturecertchainurl", "")
    validar_url_certificado(url)
    pem = await _baixar_certificado(url)
    folha = verificar_cadeia(pem, raizes or _raizes_confiaveis())
    verificar_assinatura(folha, cabecalhos, corpo)
    verificar_horario(timestamp)
