from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url=settings.api_docs_url,
    redoc_url=settings.api_redoc_url,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_method_list,
    allow_headers=settings.cors_allow_header_list,
)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get('/', tags=['system'])
def root() -> dict[str, str]:
    return {
        'name': settings.app_name,
        'docs': settings.api_docs_url,
        'health': f'{settings.api_v1_prefix}/health',
    }
