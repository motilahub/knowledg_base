from importlib.util import find_spec

from fastapi import APIRouter

from app.core.config import get_settings
from app.db.session import check_database
from app.services.vector_store import check_chroma

router = APIRouter()


@router.get('/health')
def health() -> dict[str, object]:
    settings = get_settings()
    components = {
        'api': {'status': 'ok'},
        'postgresql': check_database(),
        'chroma': check_chroma(),
        'llm': {
            'status': 'configured' if settings.llm_is_configured else 'unconfigured',
            'provider': settings.llm_provider,
            'model': settings.active_llm_model,
        },
        'paddleocr': {
            'status': 'available' if find_spec('paddleocr') else 'unavailable',
            'language': settings.paddleocr_language,
        },
    }
    unavailable = {'error', 'unavailable'}
    overall_status = 'degraded' if any(
        component.get('status') in unavailable for component in components.values()
    ) else 'ok'
    return {'status': overall_status, 'components': components}

