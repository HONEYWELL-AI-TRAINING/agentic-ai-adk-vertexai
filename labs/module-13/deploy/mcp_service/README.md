# `deploy/mcp_service/`

What Cloud Run needs that the local server does not: a container (`Dockerfile`), an entry point that binds `0.0.0.0:$PORT`
(`main.py`), published signing keys (`DESK_JWKS_URI`), and a secret mounted at run time (`TICKETING_API_KEY`).

`main.py` imports the Module 6 server unchanged. The image is **illustrative**: the labs never build it (that needs Docker and a
project); Lab 01 Part 5 checks the one behaviour that matters offline, that an anonymous request to `/mcp` is refused.
