# security.py
from fastapi import Security, HTTPException, status
from fastapi.security.api_key import APIKeyHeader

API_KEY = "pl2311"
api_key_header = APIKeyHeader(name="X-API-KEY", auto_error=False)

def verificar_api_key(header_key: str = Security(api_key_header)):
    if header_key != API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Acesso não autorizado. Chave inválida."
        )
    return header_key