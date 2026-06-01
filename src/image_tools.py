from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
import os
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[int, int, int, int]


@dataclass(frozen=True)
class ImageAnalysis:
    width: int
    height: int
    mode: str
    brightness: float
    contrast: float
    edge_density: float | None
    sharpness: float | None
    dominant_colors: tuple[str, ...]
    detections: tuple[Detection, ...]
    yolo_status: str
    scene_notes: tuple[str, ...]

    @property
    def object_counts(self) -> dict[str, int]:
        return dict(Counter(item.label for item in self.detections))


def read_image(uploaded_file: Any) -> Image.Image:
    """Read a Streamlit uploaded file as an RGB PIL image."""
    return Image.open(BytesIO(uploaded_file.getvalue())).convert("RGB")


def _hex_color(rgb: np.ndarray) -> str:
    r, g, b = [int(v) for v in rgb]
    return f"#{r:02x}{g:02x}{b:02x}"


def dominant_colors(image: Image.Image, color_count: int = 5) -> tuple[str, ...]:
    small = image.resize((96, 96))
    pixels = np.asarray(small).reshape(-1, 3)

    try:
        import cv2

        compact_pixels = np.float32(pixels)
        _, labels, centers = cv2.kmeans(
            compact_pixels,
            color_count,
            None,
            (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 25, 0.2),
            3,
            cv2.KMEANS_PP_CENTERS,
        )
        counts = np.bincount(labels.flatten())
        order = np.argsort(counts)[::-1]
        return tuple(_hex_color(centers[i]) for i in order[:color_count])
    except Exception:
        quantized = small.convert("P", palette=Image.Palette.ADAPTIVE, colors=color_count)
        palette = quantized.getpalette() or []
        counts = quantized.getcolors() or []
        ordered = sorted(counts, reverse=True)
        colors: list[str] = []
        for _, index in ordered[:color_count]:
            base = index * 3
            colors.append(_hex_color(np.array(palette[base : base + 3])))
        return tuple(colors)


def image_quality(image: Image.Image) -> tuple[float, float, float | None, float | None]:
    pixels = np.asarray(image)
    brightness = float(np.mean(pixels))
    contrast = float(np.std(pixels))

    try:
        import cv2

        gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        edges = cv2.Canny(gray, 90, 170)
        edge_density = float(np.count_nonzero(edges) / edges.size)
    except Exception:
        sharpness = None
        edge_density = None

    return brightness, contrast, edge_density, sharpness


def scene_notes(image: Image.Image, brightness: float, contrast: float, edge_density: float | None) -> tuple[str, ...]:
    width, height = image.size
    notes: list[str] = []
    orientation = "landscape" if width > height else "portrait" if height > width else "square"
    notes.append(f"{orientation} composition")

    if brightness >= 170:
        notes.append("high-key lighting")
    elif brightness < 85:
        notes.append("low-light image")
    else:
        notes.append("balanced exposure")

    if contrast >= 70:
        notes.append("strong tonal contrast")
    elif contrast < 38:
        notes.append("soft low-contrast tones")

    if edge_density is not None:
        if edge_density >= 0.14:
            notes.append("many fine details or busy background")
        elif edge_density < 0.045:
            notes.append("simple scene with broad smooth areas")

    return tuple(notes)


def _prepare_yolo_environment() -> None:
    workspace_root = Path(__file__).resolve().parents[1]
    os.environ.setdefault("YOLO_CONFIG_DIR", str(workspace_root))


_prepare_yolo_environment()


@lru_cache(maxsize=3)
def _load_yolo_model(model_name: str):
    from ultralytics import YOLO

    return YOLO(model_name)


def run_yolo(
    image: Image.Image,
    model_name: str = "yolov8n.pt",
    confidence: float = 0.25,
) -> tuple[tuple[Detection, ...], str]:
    _prepare_yolo_environment()

    try:
        from ultralytics import YOLO
    except Exception as exc:
        return (), f"YOLO is installed/configured incorrectly: {exc}"

    try:
        model = _load_yolo_model(model_name)
        result = model.predict(np.asarray(image), conf=confidence, verbose=False)[0]
    except Exception as exc:
        return (), f"YOLO could not run: {exc}"

    detections: list[Detection] = []
    names = result.names
    for box in result.boxes:
        class_id = int(box.cls[0])
        label = str(names.get(class_id, class_id))
        score = float(box.conf[0])
        x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
        detections.append(Detection(label=label, confidence=score, box=(x1, y1, x2, y2)))

    status = f"YOLO found {len(detections)} object(s)." if detections else "YOLO did not find confident objects."
    return tuple(detections), status


def analyze_image(
    image: Image.Image,
    model_name: str = "yolov8n.pt",
    confidence: float = 0.25,
    run_detection: bool = True,
) -> ImageAnalysis:
    brightness, contrast, edge_density, sharpness = image_quality(image)
    detections: tuple[Detection, ...] = ()
    yolo_status = "YOLO detection is disabled."

    if run_detection:
        detections, yolo_status = run_yolo(image, model_name=model_name, confidence=confidence)

    return ImageAnalysis(
        width=image.width,
        height=image.height,
        mode=image.mode,
        brightness=brightness,
        contrast=contrast,
        edge_density=edge_density,
        sharpness=sharpness,
        dominant_colors=dominant_colors(image),
        detections=detections,
        yolo_status=yolo_status,
        scene_notes=scene_notes(image, brightness, contrast, edge_density),
    )


def summarize_analysis(analysis: ImageAnalysis) -> str:
    quality = "bright" if analysis.brightness >= 150 else "dim" if analysis.brightness < 90 else "balanced"
    sharpness = "unknown sharpness"
    if analysis.sharpness is not None:
        sharpness = "sharp" if analysis.sharpness >= 120 else "soft or blurry"

    edge_density = "unknown edge density"
    if analysis.edge_density is not None:
        edge_density = f"{analysis.edge_density:.1%} edge density"

    counts = analysis.object_counts
    objects = "no confident YOLO objects"
    if counts:
        objects = ", ".join(f"{count} {label}" for label, count in sorted(counts.items()))

    return (
        f"Image size: {analysis.width}x{analysis.height}. "
        f"Lighting looks {quality}; contrast is {analysis.contrast:.1f}; detail looks {sharpness} with {edge_density}. "
        f"Detected objects: {objects}. "
        f"Scene signals: {', '.join(analysis.scene_notes)}. "
        f"Dominant colors: {', '.join(analysis.dominant_colors)}."
    )


def detection_rows(analysis: ImageAnalysis) -> list[dict[str, Any]]:
    return [
        {
            "Object": detection.label,
            "Confidence": round(detection.confidence, 3),
            "Box": detection.box,
        }
        for detection in analysis.detections
    ]


def annotated_image(image: Image.Image, analysis: ImageAnalysis) -> Image.Image:
    canvas = image.copy()
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    palette = ("#16a34a", "#f97316", "#2563eb", "#dc2626", "#9333ea", "#0891b2")

    for index, detection in enumerate(analysis.detections):
        color = palette[index % len(palette)]
        x1, y1, x2, y2 = detection.box
        label = f"{detection.label} {detection.confidence:.2f}"
        draw.rectangle((x1, y1, x2, y2), outline=color, width=3)
        try:
            left, top, right, bottom = draw.textbbox((x1, y1), label, font=font)
            label_height = bottom - top + 6
            label_width = right - left + 8
        except Exception:
            label_width = max(80, len(label) * 7)
            label_height = 18
        label_y = max(0, y1 - label_height)
        draw.rectangle((x1, label_y, x1 + label_width, label_y + label_height), fill=color)
        draw.text((x1 + 4, label_y + 3), label, fill="#ffffff", font=font)

    return canvas


def ask_blip_vqa(image: Image.Image, question: str) -> tuple[str | None, str]:
    try:
        from transformers import pipeline
    except Exception as exc:
        return None, f"BLIP VQA is not available: {exc}"

    try:
        vqa = pipeline("visual-question-answering", model="Salesforce/blip-vqa-base")
        result = vqa(image, question, top_k=1)
    except Exception as exc:
        return None, f"BLIP VQA could not run: {exc}"

    if isinstance(result, list) and result:
        answer = result[0].get("answer")
        if answer:
            return str(answer), "Answered with BLIP VQA."

    return None, "BLIP VQA did not return an answer."
