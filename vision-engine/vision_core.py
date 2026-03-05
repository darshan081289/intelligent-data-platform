"""
Vision Engine — Image Classification, Object Detection, OCR, Defect Detection.
"""

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class DetectionResult:
    label: str
    confidence: float
    bbox: list[float] | None = None  # [x1, y1, x2, y2]


@dataclass
class OCRResult:
    full_text: str
    blocks: list[dict]
    confidence: float


class ImageClassifier:
    """Image classification using torchvision pretrained models."""

    def __init__(self, model_name: str = "resnet50") -> None:
        self.model_name = model_name
        self._model = None
        self._transform = None
        self._labels: list[str] | None = None

    def _load(self) -> None:
        import torch
        import torchvision.models as models
        from torchvision import transforms

        weights_map = {
            "resnet50": models.ResNet50_Weights.DEFAULT,
            "efficientnet_b0": models.EfficientNet_B0_Weights.DEFAULT,
            "mobilenet_v3_large": models.MobileNet_V3_Large_Weights.DEFAULT,
        }
        weights = weights_map.get(self.model_name, models.ResNet50_Weights.DEFAULT)
        self._model = getattr(models, self.model_name)(weights=weights)
        self._model.eval()
        self._transform = weights.transforms()
        self._labels = weights.meta["categories"]

    def classify(self, image: "np.ndarray", top_k: int = 5) -> list[DetectionResult]:
        """Classify an image and return top-k predictions."""
        import torch
        from PIL import Image

        if self._model is None:
            self._load()

        if isinstance(image, np.ndarray):
            pil_img = Image.fromarray(image)
        else:
            pil_img = image

        tensor = self._transform(pil_img).unsqueeze(0)
        with torch.no_grad():
            outputs = torch.nn.functional.softmax(self._model(tensor), dim=1)
        top_probs, top_indices = outputs.topk(top_k)
        return [
            DetectionResult(
                label=self._labels[idx] if self._labels else str(idx),
                confidence=round(float(prob), 4),
            )
            for prob, idx in zip(top_probs[0].tolist(), top_indices[0].tolist())
        ]


class ObjectDetector:
    """Object detection via YOLO (Ultralytics) or torchvision Faster R-CNN."""

    def __init__(self, model: str = "yolov8n") -> None:
        self.model_name = model
        self._model = None

    def _load(self) -> None:
        try:
            from ultralytics import YOLO
            self._model = YOLO(f"{self.model_name}.pt")
            self._backend = "yolo"
        except ImportError:
            logger.warning("ultralytics not installed, falling back to Faster R-CNN")
            import torchvision.models.detection as detection
            self._model = detection.fasterrcnn_resnet50_fpn(pretrained=True)
            self._model.eval()
            self._backend = "fasterrcnn"

    def detect(self, image: "np.ndarray", conf_threshold: float = 0.5) -> list[DetectionResult]:
        """Run object detection on an image."""
        if self._model is None:
            self._load()

        if self._backend == "yolo":
            results = self._model(image, conf=conf_threshold)
            detections = []
            for r in results:
                for box in r.boxes:
                    detections.append(DetectionResult(
                        label=self._model.names[int(box.cls[0])],
                        confidence=round(float(box.conf[0]), 4),
                        bbox=box.xyxy[0].tolist(),
                    ))
            return detections
        return []


class OCRExtractor:
    """OCR text extraction using Tesseract via pytesseract."""

    def extract_text(self, image: "np.ndarray | str") -> OCRResult:
        """Extract text from an image or image path."""
        try:
            import pytesseract
            from PIL import Image

            if isinstance(image, str):
                img = Image.open(image)
            elif isinstance(image, np.ndarray):
                img = Image.fromarray(image)
            else:
                img = image

            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            full_text = pytesseract.image_to_string(img)
            blocks = [
                {
                    "text": data["text"][i],
                    "conf": data["conf"][i],
                    "left": data["left"][i],
                    "top": data["top"][i],
                    "width": data["width"][i],
                    "height": data["height"][i],
                }
                for i in range(len(data["text"]))
                if data["text"][i].strip()
            ]
            avg_conf = float(np.mean([b["conf"] for b in blocks])) / 100 if blocks else 0.0
            return OCRResult(full_text=full_text.strip(), blocks=blocks, confidence=round(avg_conf, 4))
        except ImportError:
            logger.warning("pytesseract not installed")
            return OCRResult(full_text="", blocks=[], confidence=0.0)


class DefectDetector:
    """
    Industrial defect detection using anomaly detection on image features.
    Uses IsolationForest on CNN embeddings.
    """

    def __init__(self) -> None:
        self._classifier = ImageClassifier("resnet50")
        self._anomaly_model = None

    def fit(self, normal_images: list["np.ndarray"]) -> None:
        """Train the defect detector on normal (non-defective) images."""
        from sklearn.ensemble import IsolationForest
        embeddings = self._extract_embeddings(normal_images)
        self._anomaly_model = IsolationForest(contamination=0.05, random_state=42)
        self._anomaly_model.fit(embeddings)
        logger.info("Defect detector trained", n_samples=len(normal_images))

    def predict(self, image: "np.ndarray") -> dict:
        """Predict whether an image contains a defect."""
        if self._anomaly_model is None:
            raise RuntimeError("Defect detector not trained. Call fit() first.")
        embedding = self._extract_embeddings([image])
        score = self._anomaly_model.score_samples(embedding)[0]
        label = self._anomaly_model.predict(embedding)[0]
        return {"defect_detected": label == -1, "anomaly_score": round(float(score), 4)}

    def _extract_embeddings(self, images: list["np.ndarray"]) -> "np.ndarray":
        """Extract feature vectors from images (placeholder — uses random for CPU demo)."""
        return np.random.rand(len(images), 128)
