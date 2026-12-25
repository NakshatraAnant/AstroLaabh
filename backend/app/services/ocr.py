"""Text recognition for screenshots and scanned pages.

One detector finds text lines; each line is read by an English/Hinglish model and, when that reads poorly, by a
Hindi model. The better reading wins, so mixed-script chats work without the user choosing a language.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass

import cv2
import numpy as np

from ..core.config import get_settings

_HINDI = re.compile(r"[\u0900-\u097f]")
_AMOUNT = re.compile(r"\d[\d,.]{2,}")
_WORDLIKE = re.compile(r"[^\W_]")


@dataclass
class TextLine:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    score: float
    hindi: bool = False
    numbers_unclear: bool = False  # the two models disagree about an amount

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> float:
        return self.y1 - self.y0


def _widen(box: np.ndarray, width: int) -> np.ndarray:
    """A line holding one short word is easier to read with some background around it."""
    w, h = box[:, 0].max() - box[:, 0].min(), box[:, 1].max() - box[:, 1].min()
    if w >= 2 * h:
        return box
    middle = (box[:, 0].max() + box[:, 0].min()) / 2
    out = box.copy()
    out[:, 0] = np.clip(np.where(box[:, 0] < middle, box[:, 0] - 0.35 * h, box[:, 0] + 0.35 * h), 0, width - 1)
    return out


def _amounts(text: str) -> list[str]:
    text = re.sub(r"\d{1,2}\s?[:.;,]?\s?\d{2}\s*[AaPp]\s?\.?\s?[MmNnRr].*$", "", text)  # the message time is not an amount
    return [m.group().strip(".,") for m in _AMOUNT.finditer(text)]


def _restore_rupee(text: str, second: str) -> str:
    """The English model often reads the rupee sign as a digit or letter (₹34,000 -> 734,000), which would change
    a price tenfold. When the second model sees ₹ before the same digits, its reading is used for that amount."""
    for m in re.finditer(r"₹\s?(\d[\d,]*(?:\.\d+)?)", second):
        amount = m.group(1).rstrip(",")
        if re.search(rf"₹\s?{re.escape(amount)}", text):
            continue
        text = re.sub(rf"(?:(?<![A-Za-z\d.,₹])[A-Za-z*]\s?|(?<![\d.,₹])\d|(?<![\d.,₹])){re.escape(amount)}(?!\d)", f"₹{amount}", text, count=1)
    return re.sub(r"(?<=[A-Za-z])₹", " ₹", text)


class OcrEngine:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._english = self._hindi = None

    @property
    def available(self) -> bool:
        folder = get_settings().models_dir / "ocr"
        return all((folder / f"{name}_PP-OCRv5_rec_mobile.onnx").is_file() for name in ("en", "devanagari"))

    def _load(self) -> None:
        from rapidocr import LangRec, OCRVersion, RapidOCR

        folder = get_settings().models_dir / "ocr"

        def build(language, file: str):
            return RapidOCR(params={
                "Global.log_level": "error", "EngineConfig.onnxruntime.intra_op_num_threads": 4, "Det.limit_type": "max", "Det.limit_side_len": 1280, "Det.box_thresh": 0.45,
                "Rec.lang_type": language, "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_path": str(folder / file),
            })

        self._english = build(LangRec.EN, "en_PP-OCRv5_rec_mobile.onnx")
        self._hindi = build(LangRec.DEVANAGARI, "devanagari_PP-OCRv5_rec_mobile.onnx")

    def read(self, image: np.ndarray) -> list[TextLine]:
        with self._lock:
            if self._english is None:
                self._load()
            found = self._english._load_det_model()(image)
            if found.boxes is None or not len(found.boxes):
                return []
            boxes = [_widen(b, image.shape[1]) for b in found.boxes]
            crops = self._english.crop_text_regions(image, np.stack(boxes))
            readings = self._english.recognize_txt(crops)
            lines = []
            weak = []
            for i, box in enumerate(found.boxes):
                xs, ys = box[:, 0], box[:, 1]
                lines.append(TextLine(float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max()), (readings.txts[i] or "").strip(), float(readings.scores[i])))
                if lines[-1].score < 0.93 or not lines[-1].text or _AMOUNT.search(lines[-1].text):
                    weak.append(i)
            if weak:
                second = self._hindi.recognize_txt([crops[i] for i in weak])
                for i, text, score in zip(weak, second.txts, second.scores, strict=True):
                    text = (text or "").strip()
                    share = len(_HINDI.findall(text)) / max(1, len(re.findall(r"[^\W\d_]|[\u0900-\u097f]", text)))
                    if text and share >= 0.35 and score > lines[i].score - 0.12:
                        lines[i].text, lines[i].score, lines[i].hindi = text, float(score), True
                    elif score > 0.6:
                        lines[i].text = _restore_rupee(lines[i].text, text)
                        lines[i].numbers_unclear = _amounts(lines[i].text) != _amounts(text)
            return [l for l in lines if _WORDLIKE.search(l.text) or l.score < 0.6]  # lone ticks, arrows and bullets are not text

    def text(self, image: np.ndarray) -> str:
        rows = sorted(self.read(cv2.cvtColor(image, cv2.COLOR_RGB2BGR)), key=lambda l: (round(l.cy / 12), l.x0))
        return "\n".join(l.text for l in rows)

    def release(self) -> None:
        with self._lock:
            self._english = self._hindi = None


engine = OcrEngine()


def page_scale(page, wanted: float, longest: int = 4000) -> float:
    """A PDF can declare pages of any size. The picture of a page never gets longer than `longest` pixels."""
    return min(wanted, longest / max(*page.get_size(), 1))


def decode_image(data: bytes, max_side: int = 6000) -> np.ndarray:
    """Decodes with Pillow so phone rotation is respected and oversized images are refused before use."""
    import io

    from PIL import Image, ImageOps

    from .extraction import ExtractionError

    Image.MAX_IMAGE_PIXELS = 60_000_000
    try:
        with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as im:  # no other reader is ever started for uploaded files
            if max(im.size) > 20_000 or im.size[0] * im.size[1] > Image.MAX_IMAGE_PIXELS:
                raise ExtractionError("image_too_large", "This image is too large. Upload a normal screenshot.")
            im = ImageOps.exif_transpose(im).convert("RGB")
            if max(im.size) > max_side:
                im.thumbnail((max_side, max_side))
            return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("bad_image", "This image could not be opened. It may be damaged.") from exc


def sharpness(image: np.ndarray, lines: list[TextLine]) -> float:
    """Edge strength inside text areas, relative to text contrast. Low values mean a blurred screenshot."""
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    values = []
    for l in lines[:60]:
        crop = grey[int(max(0, l.y0)):int(l.y1) + 1, int(max(0, l.x0)):int(l.x1) + 1]
        if crop.size < 100:
            continue
        scale = 32 / crop.shape[0]
        crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        contrast = float(np.percentile(crop, 97) - np.percentile(crop, 3)) + 1
        values.append(float(cv2.Laplacian(crop, cv2.CV_64F).std()) / contrast)
    return round(float(np.median(values)), 3) if values else 0.0
