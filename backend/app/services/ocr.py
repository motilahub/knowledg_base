from functools import lru_cache
from math import ceil
from statistics import median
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
    lines = _recognize_single_image(image)
    settings = get_settings()
    if not settings.ocr_refine_enabled or len(lines) < 2:
        return lines

    typical_line_height = median(
        bottom - top
        for _, top, _, bottom in (_box_bounds(line['box']) for line in lines)
    )
    refinement_lines: list[dict[str, object]] = []
    for tile_top, tile_bottom in _refinement_tiles(
        lines,
        image.shape[0],
        settings.ocr_refine_gap_height_ratio,
        settings.ocr_refine_tile_height,
        settings.ocr_refine_tile_overlap,
    ):
        for line in _recognize_single_image(image[tile_top:tile_bottom]):
            box = np.asarray(line['box'], dtype=float)
            box[:, 1] += tile_top
            line_height = float(box[:, 1].max() - box[:, 1].min())
            if line_height > typical_line_height * settings.ocr_refine_max_line_height_ratio:
                continue
            refinement_lines.append({**line, 'box': box.tolist()})

    return _merge_lines(
        lines,
        refinement_lines,
        settings.ocr_result_merge_iou_threshold,
        settings.ocr_result_merge_containment_threshold,
    )


def _recognize_single_image(image: np.ndarray[Any, Any]) -> list[dict[str, object]]:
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


def _refinement_tiles(
    lines: list[dict[str, object]],
    image_height: int,
    gap_height_ratio: float,
    tile_height: int,
    tile_overlap: int,
) -> list[tuple[int, int]]:
    bounds = sorted((_box_bounds(line['box']) for line in lines), key=lambda item: item[1])
    typical_line_height = median(bottom - top for _, top, _, bottom in bounds)
    minimum_gap_height = typical_line_height * gap_height_ratio
    tiles: set[tuple[int, int]] = set()

    for previous, current in zip(bounds, bounds[1:]):
        gap_top = previous[3]
        gap_bottom = current[1]
        if gap_bottom - gap_top < minimum_gap_height:
            continue

        region_top = max(0, int(gap_top) - tile_overlap)
        region_bottom = min(image_height, ceil(gap_bottom) + tile_overlap)
        if region_bottom - region_top <= tile_height:
            center = (gap_top + gap_bottom) / 2
            centered_top = int(center - tile_height / 2)
            for offset in (-tile_overlap, 0, tile_overlap):
                tile_top = max(
                    0,
                    min(centered_top + offset, image_height - tile_height),
                )
                tiles.add((tile_top, min(image_height, tile_top + tile_height)))
            continue

        tile_top = region_top
        while tile_top < region_bottom:
            tile_bottom = min(tile_top + tile_height, image_height)
            tiles.add((tile_top, tile_bottom))
            if tile_bottom >= region_bottom or tile_bottom == image_height:
                break
            tile_top = tile_bottom - tile_overlap

    return sorted(tiles)


def _merge_lines(
    primary_lines: list[dict[str, object]],
    refinement_lines: list[dict[str, object]],
    iou_threshold: float,
    containment_threshold: float,
) -> list[dict[str, object]]:
    merged = list(primary_lines)
    for line in refinement_lines:
        if not any(
            _box_iou(line['box'], existing['box']) >= iou_threshold
            or _box_containment(line['box'], existing['box']) >= containment_threshold
            for existing in merged
        ):
            merged.append(line)
    return sorted(merged, key=_line_position)


def _line_position(line: dict[str, object]) -> tuple[float, float]:
    left, top, _, _ = _box_bounds(line['box'])
    return top, left


def _box_bounds(box: object) -> tuple[float, float, float, float]:
    points = np.asarray(box, dtype=float)
    return (
        float(points[:, 0].min()),
        float(points[:, 1].min()),
        float(points[:, 0].max()),
        float(points[:, 1].max()),
    )


def _box_iou(first_box: object, second_box: object) -> float:
    intersection_area, first_area, second_area = _box_areas(first_box, second_box)
    union_area = first_area + second_area - intersection_area
    return intersection_area / union_area if union_area else 0.0


def _box_containment(first_box: object, second_box: object) -> float:
    intersection_area, first_area, second_area = _box_areas(first_box, second_box)
    smaller_area = min(first_area, second_area)
    return intersection_area / smaller_area if smaller_area else 0.0


def _box_areas(first_box: object, second_box: object) -> tuple[float, float, float]:
    first_left, first_top, first_right, first_bottom = _box_bounds(first_box)
    second_left, second_top, second_right, second_bottom = _box_bounds(second_box)
    intersection_width = max(0.0, min(first_right, second_right) - max(first_left, second_left))
    intersection_height = max(0.0, min(first_bottom, second_bottom) - max(first_top, second_top))
    intersection_area = intersection_width * intersection_height
    first_area = (first_right - first_left) * (first_bottom - first_top)
    second_area = (second_right - second_left) * (second_bottom - second_top)
    return intersection_area, first_area, second_area
