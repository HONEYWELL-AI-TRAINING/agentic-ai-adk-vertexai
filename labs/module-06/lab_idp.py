# lab_idp.py: a stand-in identity provider that signs the lab's access tokens (Module 6 guide §6.3)
"""Lab infrastructure. A real deployment uses the organisation's identity provider and the server
reads its published keys (``DESK_JWKS_URI``). Here we keep an RSA key pair under ``outputs/lab_idp/``
and mint short-lived tokens with FastMCP's ``RSAKeyPair`` test helper::

    python lab_idp.py service-desk-agent tickets:read            # prints a token
    python lab_idp.py vscode-eng-104 tickets:read tickets:write

Tokens are secrets: keep them in the shell (``export DESK_MCP_TOKEN=$(python lab_idp.py ...)``),
never in ``.env``, a notebook output or a file under version control.
"""

from __future__ import annotations

import sys

from fastmcp.server.auth.providers.jwt import RSAKeyPair
from pydantic import SecretStr

from service_desk_mcp.settings import ISSUER, OUTPUTS, URL

KEYS = OUTPUTS / "lab_idp"


def key_pair() -> RSAKeyPair:
    """Load the lab's key pair, creating it (and the server's ``public.pem``) on first use."""
    private, public = KEYS / "private.pem", KEYS / "public.pem"
    if private.is_file() and public.is_file():
        return RSAKeyPair(private_key=SecretStr(private.read_text()), public_key=public.read_text())
    KEYS.mkdir(parents=True, exist_ok=True)
    pair = RSAKeyPair.generate()
    private.write_text(pair.private_key.get_secret_value())
    private.chmod(0o600)
    public.write_text(pair.public_key)
    return pair


def mint(client: str, scopes: list[str], hours: float = 8, audience: str = URL) -> str:
    return key_pair().create_token(subject=client, issuer=ISSUER, audience=audience, scopes=scopes,
                                   expires_in_seconds=int(hours * 3600))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: python lab_idp.py <client-id> <scope> [<scope> ...]")
    print(mint(sys.argv[1], sys.argv[2:]))
