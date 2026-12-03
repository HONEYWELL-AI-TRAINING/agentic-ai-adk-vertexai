# Illustrative: build from the repo root so the image holds labs/module-06's service_desk_mcp package.
#   docker build -f labs/module-13/deploy/mcp_service/Dockerfile -t service-desk-mcp:local .
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
RUN pip install --no-cache-dir fastmcp httpx pydantic
COPY labs/module-06/service_desk_mcp /app/service_desk_mcp
COPY labs/module-06/data /app/data
COPY labs/module-13/deploy/mcp_service/main.py /app/main.py
# No key, token or password in the image. TICKETING_API_KEY comes from Secret Manager at run time (--set-secrets),
# and DESK_JWKS_URI and TICKETING_URL are plain settings (--set-env-vars).
USER 65534
EXPOSE 8080
CMD ["python", "main.py"]
