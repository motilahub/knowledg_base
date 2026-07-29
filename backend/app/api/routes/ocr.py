from io import BytesIO

import numpy as np
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.services.ocr import recognize_image

router = APIRouter()


@router.post('/recognize')
async def recognize(file: UploadFile = File(...)) -> dict[str, object]:
    if not file.content_type or not file.content_type.startswith('image/'):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail='当前基础接口仅支持图片文件。',
        )

    try:
        image = Image.open(BytesIO(await file.read())).convert('RGB')
    except UnidentifiedImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='无法识别上传的图片。',
        ) from exc

    lines = recognize_image(np.asarray(image))
    return {
        'filename': file.filename,
        'text': '\n'.join(line['text'] for line in lines),
        'lines': lines,
    }

