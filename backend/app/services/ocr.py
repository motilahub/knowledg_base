from functools import lru_cache
from typing import Any

import numpy as np

from app.core.config import get_settings


@lru_cache
def get_ocr_engine() -> Any:
    from paddleocr import PaddleOCR

    settings = get_settings()
    return PaddleOCR(
        use_angle_cls=settings.paddleocr_use_angle_cls,
        lang=settings.paddleocr_language,
        show_log=settings.paddleocr_show_log,
    )


def recognize_image(image: np.ndarray[Any, Any]) -> list[dict[str, object]]:
    result = get_ocr_engine().ocr(image, cls=True)
    detected_lines = result[0] if result else []
    return [
        {
            'text': line[1][0],
            'confidence': round(float(line[1][1]), 4),
            'box': line[0],
        }
        for line in detected_lines or []
    ]
