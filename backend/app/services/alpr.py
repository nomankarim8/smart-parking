from io import BytesIO
from importlib.util import find_spec
from pathlib import Path
from importlib.metadata import PackageNotFoundError, version
import threading
 
import cv2
import numpy as np
from PIL import Image

from app.core.config import settings
from app.services.plate import parse_plate

VEHICLE_CLASSES = {
    "car": "CAR",
    "motorcycle": "MOTORCYCLE",
    "motorbike": "MOTORCYCLE",
    "bus": "BUS",
    "truck": "TRUCK",
}
PLATE_CLASS_NAMES = {
    "plate",
    "license plate",
    "licence plate",
    "number plate",
}


class ALPRService:
    """Dual-engine ALPR: optional YOLO plate detection + English/Bengali OCR."""

    def __init__(self):
        self.reader = None
        self.detector = None
        self.vehicle_detector = None
        self._easyocr_device = "cpu"
        self._ocr_attempted = False
        self._tesseract_available = False
        self._tesseract_error: str | None = None
        self._tesseract_languages: list[str] = []
        self._easyocr_error: str | None = None
        self._detector_error: str | None = None
        self._vehicle_detector_error: str | None = None
        self._inference_error: str | None = None
        self._ocr_init_lock = threading.Lock()
        self._ocr_read_lock = threading.Lock()
        self._model_inference_lock = threading.RLock()
        self.detector_name = "Manual verification"

        self.plate_model_path = self._resolve_model_path(settings.PLATE_MODEL_PATH)
        if self.plate_model_path.is_file():
            try:
                self.detector = self._load_detector(self.plate_model_path, "plate")
                self.detector_name = "YOLO"
            except Exception as exc:
                self.detector = None
                self._detector_error = self._format_error(exc)
                self.detector_name = "Plate detector unavailable"
        self.vehicle_model_path = self._resolve_model_path(settings.VEHICLE_MODEL_PATH)
        if self.vehicle_model_path.is_file():
            try:
                self.vehicle_detector = self._load_detector(self.vehicle_model_path, "vehicle")
            except Exception as exc:
                self.vehicle_detector = None
                self._vehicle_detector_error = self._format_error(exc)

        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
            self._tesseract_available = bool(pytesseract.get_tesseract_version())
            if self._tesseract_available:
                self._tesseract_languages = pytesseract.get_languages(config="")
        except Exception as exc:
            self._tesseract_available = False
            self._tesseract_error = self._format_error(exc)

    @staticmethod
    def _format_error(exc: Exception) -> str:
        detail = str(exc).strip()
        return f"{type(exc).__name__}: {detail[:240]}" if detail else type(exc).__name__

    @staticmethod
    def _resolve_model_path(configured_path: str) -> Path:
        path = Path(configured_path).expanduser()
        if path.is_absolute():
            return path
        backend_root = Path(__file__).resolve().parents[2]
        project_root = backend_root.parent
        candidates = (
            Path.cwd() / path,
            backend_root / path,
            project_root / path,
        )
        for candidate in candidates:
            if candidate.is_file():
                return candidate.resolve()
        return (Path.cwd() / path).resolve()

    @staticmethod
    def _model_class_names(model) -> dict[int, str]:
        names = getattr(model, "names", None)
        if isinstance(names, dict):
            return {int(class_id): str(name).strip() for class_id, name in names.items()}
        if isinstance(names, (list, tuple)):
            return {class_id: str(name).strip() for class_id, name in enumerate(names)}
        return {}

    @classmethod
    def _load_detector(cls, path: Path, expected_kind: str):
        from ultralytics import YOLO

        model = YOLO(str(path))
        if getattr(model, "task", None) not in (None, "detect"):
            raise ValueError(f"{expected_kind} weights must be an object-detection model.")
        names = cls._model_class_names(model)
        normalized_names = {name.casefold().replace("_", " ") for name in names.values()}
        if expected_kind == "vehicle" and not normalized_names.intersection(VEHICLE_CLASSES):
            raise ValueError("Vehicle weights contain none of the supported vehicle classes.")
        if expected_kind == "plate" and not normalized_names.intersection(PLATE_CLASS_NAMES):
            raise ValueError("Plate weights contain no recognized license-plate class.")
        return model

    def status(self) -> dict:
        plate_model_exists = self.plate_model_path.is_file()
        vehicle_model_exists = self.vehicle_model_path.is_file()
        try:
            easyocr_installed = find_spec("easyocr") is not None
        except (ImportError, ValueError):
            easyocr_installed = False

        easyocr_languages: dict[str, str] = {}
        if easyocr_installed:
            try:
                from easyocr.config import all_lang_list
                easyocr_languages = {
                    language: "LANGUAGE_AVAILABLE" if language in all_lang_list else "LANGUAGE_MISSING"
                    for language in settings.OCR_LANGUAGES
                }
            except Exception:
                easyocr_languages = {
                    language: "LANGUAGE_MISSING" for language in settings.OCR_LANGUAGES
                }
        else:
            easyocr_languages = {
                language: "LANGUAGE_MISSING" for language in settings.OCR_LANGUAGES
            }

        if self.detector is not None:
            detector_status = "READY"
        elif self._detector_error:
            detector_status = "LOAD_ERROR"
        else:
            detector_status = "MISSING"

        if self.reader is not None:
            ocr_readiness = "OCR_READY"
        elif any(value == "LANGUAGE_MISSING" for value in easyocr_languages.values()):
            ocr_readiness = "LANGUAGE_MISSING"
        else:
            ocr_readiness = "OCR_NOT_INITIALIZED"

        easyocr_status = (
            "READY" if self.reader is not None
            else "LOAD_ERROR" if self._easyocr_error
            else "AVAILABLE_NOT_INITIALIZED" if easyocr_installed and settings.OCR_ENABLED
            else "DISABLED" if not settings.OCR_ENABLED
            else "MISSING"
        )
        try:
            ultralytics_version = version("ultralytics")
        except PackageNotFoundError:
            ultralytics_version = None
        try:
            easyocr_version = version("easyocr")
        except PackageNotFoundError:
            easyocr_version = None
        try:
            torch_version = version("torch")
        except PackageNotFoundError:
            torch_version = None
        try:
            torchvision_version = version("torchvision")
        except PackageNotFoundError:
            torchvision_version = None
        try:
            pytesseract_version = version("pytesseract")
        except PackageNotFoundError:
            pytesseract_version = None
        cuda_available = self._cuda_available()
        inference_device = self._inference_device(cuda_available)
        tesseract_languages_ready = (
            self._tesseract_available
            and "eng" in self._tesseract_languages
            and (not settings.BENGALI_OCR_ENABLED or "ben" in self._tesseract_languages)
        )
        return {
            "packages": {
                "ultralytics": {
                    "status": "PACKAGE_INSTALLED" if ultralytics_version else "PACKAGE_MISSING",
                    "version": ultralytics_version,
                },
                "easyocr": {
                    "status": "PACKAGE_INSTALLED" if easyocr_installed else "PACKAGE_MISSING",
                    "version": easyocr_version,
                },
                "torch": {
                    "status": "PACKAGE_INSTALLED" if torch_version else "PACKAGE_MISSING",
                    "version": torch_version,
                },
                "torchvision": {
                    "status": "PACKAGE_INSTALLED" if torchvision_version else "PACKAGE_MISSING",
                    "version": torchvision_version,
                },
                "opencv": {
                    "status": "PACKAGE_INSTALLED",
                    "version": cv2.__version__,
                },
                "pytesseract": {
                    "status": "PACKAGE_INSTALLED" if pytesseract_version else "PACKAGE_MISSING",
                    "version": pytesseract_version,
                },
            },
            "plate_detector": {
                "status": detector_status,
                "readiness": (
                    "MODEL_LOADED" if self.detector is not None
                    else "MODEL_LOAD_FAILED" if self._detector_error
                    else "MODEL_MISSING"
                ),
                "configured": plate_model_exists,
                "path": str(self.plate_model_path),
                "format": self.plate_model_path.suffix.lower() or None,
                "version": ultralytics_version,
                "task": getattr(self.detector, "task", None),
                "classes": list(self._model_class_names(self.detector).values()) if self.detector else [],
                "error_type": self._detector_error,
                "inference_error_type": self._inference_error,
            },
            "vehicle_detector": {
                "status": "READY" if self.vehicle_detector is not None else "LOAD_ERROR" if self._vehicle_detector_error else "MODEL_MISSING",
                "readiness": (
                    "MODEL_LOADED" if self.vehicle_detector is not None
                    else "MODEL_LOAD_FAILED" if self._vehicle_detector_error
                    else "MODEL_MISSING"
                ),
                "configured": vehicle_model_exists,
                "path": str(self.vehicle_model_path),
                "loaded": self.vehicle_detector is not None,
                "task": getattr(self.vehicle_detector, "task", None),
                "classes": list(self._model_class_names(self.vehicle_detector).values()) if self.vehicle_detector else [],
                "error_type": self._vehicle_detector_error,
                "inference_error_type": self._inference_error,
            },
            "ocr": {
                "readiness": ocr_readiness,
                "easyocr": {
                    "status": easyocr_status,
                    "languages": list(settings.OCR_LANGUAGES),
                    "language_status": easyocr_languages,
                    "device": self._easyocr_device,
                    "error_type": self._easyocr_error,
                },
                "tesseract": {
                    "status": "READY" if self._tesseract_available else "MISSING",
                    "enabled": settings.BENGALI_OCR_ENABLED,
                    "path": settings.TESSERACT_CMD,
                    "languages_available": self._tesseract_languages,
                    "bengali_ready": "ben" in self._tesseract_languages,
                    "english_ready": "eng" in self._tesseract_languages,
                    "readiness": (
                        "OCR_READY" if tesseract_languages_ready
                        else "LANGUAGE_MISSING" if self._tesseract_available
                        else "OCR_NOT_INITIALIZED"
                    ),
                    "error_type": self._tesseract_error,
                },
            },
            "inference": {
                "device_configured": settings.AI_DEVICE,
                "device_effective": inference_device,
                "cuda_available": cuda_available,
                "image_size": settings.ALPR_IMAGE_SIZE,
                "confidence_threshold": settings.ALPR_CONFIDENCE_THRESHOLD,
                "ocr_confidence_threshold": settings.OCR_CONFIDENCE_THRESHOLD,
                "opencv_version": cv2.__version__,
            },
            "automatic_plate_localization": self.detector is not None,
            "vehicle_detection": self.vehicle_detector is not None,
            "real_footage_status": "REAL_FOOTAGE_NOT_TESTED",
        }

    def _decode(self, data: bytes) -> np.ndarray:
        return np.array(Image.open(BytesIO(data)).convert("RGB"))

    @staticmethod
    def _cuda_available() -> bool:
        try:
            import torch
            return bool(torch.cuda.is_available())
        except (ImportError, OSError, RuntimeError):
            return False

    def _inference_device(self, cuda_available: bool | None = None) -> str:
        if settings.AI_DEVICE.lower() == "cpu":
            return "cpu"
        if cuda_available is None:
            cuda_available = self._cuda_available()
        return settings.AI_DEVICE if cuda_available else "cpu"
 
    def initialize_ocr(self) -> None:
        self._ensure_easyocr()

    def _ensure_easyocr(self) -> None:
        if not settings.OCR_ENABLED:
            return
        with self._ocr_init_lock:
            if self._ocr_attempted:
                return
            self._ocr_attempted = True
            try:
                import easyocr
                cuda_available = self._cuda_available()
                use_gpu = settings.AI_DEVICE.lower() != "cpu" and cuda_available
                self._easyocr_device = self._inference_device(cuda_available)
                self.reader = easyocr.Reader(
                    list(settings.OCR_LANGUAGES),
                    gpu=use_gpu,
                    verbose=False,
                )
                self._easyocr_error = None
            except Exception as exc:
                self.reader = None
                self._easyocr_error = self._format_error(exc)

    def _detect_plate(self, image: np.ndarray):
        if self.detector is None:
            return image, None, None
        try:
            with self._model_inference_lock:
                result = self.detector.predict(
                    source=image,
                    conf=settings.ALPR_CONFIDENCE_THRESHOLD,
                    imgsz=settings.ALPR_IMAGE_SIZE,
                    device=self._inference_device(),
                    verbose=False,
                )[0]
            if len(result.boxes) == 0:
                return image, None, None
            
            confs = result.boxes.conf.cpu().numpy()
            idx = int(np.argmax(confs))
            x1, y1, x2, y2 = result.boxes.xyxy[idx].cpu().numpy().astype(int)
            h, w = image.shape[:2]
            x1, y1 = max(0, min(x1, w - 1)), max(0, min(y1, h - 1))
            x2, y2 = max(x1 + 1, min(x2, w)), max(y1 + 1, min(y2, h))
            return image[y1:y2, x1:x2], [x1, y1, x2, y2], round(float(confs[idx]), 4)
        except Exception as exc:
            self._inference_error = self._format_error(exc)
            return image, None, None

    def _preprocess_variants(self, image: np.ndarray):
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        yield "gray", gray
        enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
        yield "clahe", enhanced
        yield "adaptive", cv2.adaptiveThreshold(enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
        _, otsu = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        yield "otsu", otsu

    def detect_vehicles(self, data: bytes) -> list[dict]:
        if self.vehicle_detector is None:
            return []
        try:
            image = self._decode(data)
            with self._model_inference_lock:
                result = self.vehicle_detector.predict(
                    source=image,
                    conf=settings.ALPR_CONFIDENCE_THRESHOLD,
                    imgsz=settings.ALPR_IMAGE_SIZE,
                    device=self._inference_device(),
                    verbose=False,
                )[0]
            detections = []
            names = self._model_class_names(result)
            class_ids = result.boxes.cls.cpu().numpy().astype(int)
            for box, confidence, class_id in zip(
                result.boxes.xyxy.cpu().numpy(),
                result.boxes.conf.cpu().numpy(),
                class_ids,
            ):
                class_name = names.get(int(class_id), "").strip()
                vehicle_type = VEHICLE_CLASSES.get(class_name.casefold())
                if vehicle_type is None:
                    continue
                x1, y1, x2, y2 = box.astype(int).tolist()
                detections.append({
                    "box": [x1, y1, x2, y2],
                    "confidence": round(float(confidence), 4),
                    "class_id": int(class_id),
                    "class_name": class_name,
                    "vehicle_type": vehicle_type,
                })
            return detections
        except Exception as exc:
            self._inference_error = self._format_error(exc)
            return []

    def _easy_candidates(self, image: np.ndarray):
        self._ensure_easyocr()
        if self.reader is None:
            return []
        candidates = []
        for variant_name, variant in self._preprocess_variants(image):
            try:
                with self._ocr_read_lock:
                    results = self.reader.readtext(variant, detail=1, paragraph=False)
                texts, confs = [], []
                for item in results:
                    if len(item) >= 3 and str(item[1]).strip():
                        texts.append(str(item[1]).strip())
                        confs.append(float(item[2]))
                if texts:
                    text = " ".join(texts)
                    has_bengali = any("\u0980" <= char <= "\u09ff" for char in text)
                    candidates.append({
                        "text": text,
                        "confidence": sum(confs) / len(confs),
                        "language": "bn" if has_bengali else "en",
                        "script": self._script_for_text(text),
                        "engine": "EasyOCR",
                        "variant": variant_name,
                    })
            except Exception as exc:
                self._inference_error = self._format_error(exc)
                continue
        return candidates

    @staticmethod
    def _script_for_text(text: str) -> str:
        has_bengali = any("\u0980" <= char <= "\u09ff" for char in text)
        has_english = any(("A" <= char.upper() <= "Z") for char in text)
        if has_bengali and has_english:
            return "MIXED"
        if has_bengali:
            return "BENGALI"
        if has_english:
            return "ENGLISH"
        return "UNKNOWN"
 
    def _tesseract_candidates(self, image: np.ndarray):
        if not self._tesseract_available:
            return []
        try:
            import pytesseract
            from pytesseract import Output
        except Exception:
            return []
        candidates = []
        for variant_name, variant in self._preprocess_variants(image):
            for lang in (["ben"] if settings.BENGALI_OCR_ENABLED else []) + ["eng"]:
                try:
                    if lang not in self._tesseract_languages:
                        continue
                    data = pytesseract.image_to_data(
                        variant,
                        lang=lang,
                        config="--psm 7",
                        output_type=Output.DICT,
                    )
                    texts, scores = [], []
                    for i, text in enumerate(data["text"]):
                        text = text.strip()
                        if not text:
                            continue
                        try:
                            conf = float(data["conf"][i])
                        except Exception:
                            conf = 0
                        if conf > 0:
                            texts.append(text)
                            scores.append(conf / 100.0)
                    if texts:
                        text = " ".join(texts)
                        candidates.append({
                            "text": text,
                            "confidence": sum(scores) / len(scores),
                            "language": "bn" if lang == "ben" else "en",
                            "script": self._script_for_text(text),
                            "engine": "Tesseract",
                            "variant": variant_name,
                        })
                except Exception as exc:
                    self._tesseract_error = self._format_error(exc)
                    continue
        return candidates

    def recognize(self, data: bytes) -> dict:
        image = self._decode(data)
        crop, plate_box, detection_confidence = self._detect_plate(image)
        candidates = self._easy_candidates(crop) + self._tesseract_candidates(crop)
        if not candidates:
            return {
                "input_image_url": None, "license_plate": "", "normalized_plate": "", "raw_text": "",
                "original_plate": "",
                "confidence": 0.0, "status": "MANUAL_REQUIRED", "verification_required": True,
                "detection_confidence": detection_confidence,
                "detector": self.detector_name, "plate_box": plate_box, "region_name": "", "class_bn": "",
                "class_code": "", "series_number": "", "vehicle_number": "", "vehicle_category": None,
                "suggested_category_id": None, "ocr_language": None, "ocr_engine": None,
                "ocr_script": "UNKNOWN",
            }

        ranked = []
        for candidate in candidates:
            parsed = parse_plate(candidate["text"])
            score = candidate["confidence"] + (0.20 if parsed["valid"] else 0) + (0.05 if parsed["class_code"] else 0)
            ranked.append((score, candidate, parsed))
        _, candidate, parsed = max(ranked, key=lambda x: x[0])

        confidence = candidate["confidence"]
        verification_required = (
            confidence < settings.OCR_CONFIDENCE_THRESHOLD
            or not parsed["valid"]
            or self.detector is None
            or plate_box is None
        )
        return {
            "input_image_url": None,
            "license_plate": parsed["normalized_plate"], "normalized_plate": parsed["normalized_plate"],
            "raw_text": candidate["text"], "original_plate": candidate["text"],
            "confidence": round(confidence, 4),
            "detection_confidence": detection_confidence,
            "status": "MANUAL_REQUIRED" if verification_required else "AUTO_ACCEPTED",
            "verification_required": verification_required,
            "detector": f"{self.detector_name} + {candidate['engine']}", "plate_box": plate_box,
            "region_name": parsed["region_name"], "class_bn": parsed["class_bn"], "class_code": parsed["class_code"],
            "series_number": parsed["series_number"], "vehicle_number": parsed["vehicle_number"],
            "vehicle_category": parsed["vehicle_category"], "suggested_category_id": parsed["suggested_category_id"],
            "ocr_language": candidate["language"], "ocr_engine": candidate["engine"],
            "ocr_script": candidate.get("script", self._script_for_text(candidate["text"])),
        }


alpr_service = ALPRService()
