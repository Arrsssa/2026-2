import base64
import logging
import os
from hashlib import file_digest
from io import BytesIO
from pathlib import Path
from threading import Lock
from typing import Literal

from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel


ASSETS = Path(__file__).resolve().parents[1] / 'data' / 'local' / 'vision'
WEIGHTS = {
    'resnet18-f37072fd.pth': (
        'https://download.pytorch.org/models/resnet18-f37072fd.pth',
        'f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec',
    ),
    'yolov8n.pt': (
        'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt',
        'f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36',
    ),
}
MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
MIN_PET_SCORE = 0.60
MIN_PET_MARGIN = 0.25
DETECTION_CONFIDENCE = 0.25
DOG_CLASSES = range(151, 269)
CAT_CLASSES = range(281, 286)

logger = logging.getLogger('uvicorn.error').getChild('vision')


class VisionError(Exception):
    def __init__(self, code: str, status: int) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


class Classification(BaseModel):
    label: Literal['cat', 'dog', 'uncertain']
    score: float | None = None


class Box(BaseModel):
    class_id: int
    label: str
    score: float
    xyxy: tuple[float, float, float, float]


class Detections(BaseModel):
    boxes: list[Box]
    image_jpeg_base64: str | None = None


def decode_photo(data: bytes) -> Image.Image:
    if len(data) > MAX_BYTES:
        raise VisionError('image_too_large', 413)
    try:
        with Image.open(BytesIO(data)) as source:
            if source.format not in {'JPEG', 'PNG'}:
                raise VisionError('unsupported_image', 415)
            if source.width * source.height > MAX_PIXELS:
                raise VisionError('image_too_large', 413)
            source.verify()
        with Image.open(BytesIO(data)) as source:
            return ImageOps.exif_transpose(source).convert('RGB')
    except Image.DecompressionBombError as exc:
        raise VisionError('image_too_large', 413) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise VisionError('invalid_image', 422) from exc


def verified_weights(filename: str) -> Path:
    path = ASSETS / 'weights' / filename
    try:
        with path.open('rb') as source:
            digest = file_digest(source, 'sha256').hexdigest()
    except OSError as exc:
        raise VisionError('model_unavailable', 503) from exc
    if digest != WEIGHTS[filename][1]:
        raise VisionError('model_unavailable', 503)
    return path


class VisionModels:
    def __init__(self) -> None:
        self._classifier = None
        self._detector = None
        self._classifier_lock = Lock()
        self._detector_lock = Lock()

    def _load_classifier(self):
        path = verified_weights('resnet18-f37072fd.pth')
        try:
            import torch
            from torchvision.models import ResNet18_Weights, resnet18

            weights = ResNet18_Weights.IMAGENET1K_V1
            model = resnet18(weights=None)
            model.load_state_dict(torch.load(path, map_location='cpu', weights_only=True))
            model.to('cpu').eval()
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.error('ResNet-18 could not initialize (%s)', type(exc).__name__)
            raise VisionError('model_unavailable', 503) from exc
        logger.info('Loaded ResNet-18 ImageNet-1K weights on CPU')
        return torch, model, weights.transforms()

    def _load_detector(self):
        path = verified_weights('yolov8n.pt')
        try:
            config_dir = ASSETS / 'ultralytics'
            matplotlib_dir = ASSETS / 'matplotlib'
            config_dir.mkdir(parents=True, exist_ok=True)
            matplotlib_dir.mkdir(parents=True, exist_ok=True)
            os.environ['YOLO_CONFIG_DIR'] = str(config_dir)
            os.environ['MPLCONFIGDIR'] = str(matplotlib_dir)
            os.environ['YOLO_AUTOINSTALL'] = 'false'
            os.environ['YOLO_OFFLINE'] = 'true'
            from ultralytics import YOLO, settings

            settings.update({'sync': False, 'hub': False})
            model = YOLO(str(path), task='detect')
            model.to('cpu')
        except Exception as exc:
            logger.error('YOLOv8n could not initialize (%s)', type(exc).__name__)
            raise VisionError('model_unavailable', 503) from exc
        logger.info('Loaded yolov8n.pt weights on CPU')
        return model

    def classify(self, photo: Image.Image) -> Classification:
        with self._classifier_lock:
            if self._classifier is None:
                self._classifier = self._load_classifier()
            torch, model, preprocess = self._classifier
            with torch.inference_mode():
                probabilities = torch.softmax(model(preprocess(photo).unsqueeze(0))[0], dim=0)

        cat_score = probabilities[CAT_CLASSES.start:CAT_CLASSES.stop].sum().item()
        dog_score = probabilities[DOG_CLASSES.start:DOG_CLASSES.stop].sum().item()
        top = probabilities.argmax().item()
        if cat_score >= MIN_PET_SCORE and cat_score - dog_score >= MIN_PET_MARGIN and top in CAT_CLASSES:
            return Classification(label='cat', score=cat_score)
        if dog_score >= MIN_PET_SCORE and dog_score - cat_score >= MIN_PET_MARGIN and top in DOG_CLASSES:
            return Classification(label='dog', score=dog_score)
        return Classification(label='uncertain')

    def detect(self, photo: Image.Image) -> Detections:
        photo.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        with self._detector_lock:
            if self._detector is None:
                self._detector = self._load_detector()
            result, = self._detector.predict(
                source=photo, device='cpu', imgsz=640, conf=DETECTION_CONFIDENCE,
                max_det=100, save=False, verbose=False,
            )
            if result.boxes is None or not len(result.boxes):
                return Detections(boxes=[])
            boxes = [
                Box(class_id=int(index), label=result.names[int(index)], score=score, xyxy=coordinates)
                for index, score, coordinates in zip(
                    result.boxes.cls.tolist(), result.boxes.conf.tolist(), result.boxes.xyxy.tolist(), strict=True,
                )
            ]
            # Ultralytics plot() returns BGR, while Pillow encodes RGB.
            preview = Image.fromarray(result.plot()[..., ::-1])
        output = BytesIO()
        preview.save(output, format='JPEG', quality=90)
        return Detections(boxes=boxes, image_jpeg_base64=base64.b64encode(output.getvalue()).decode('ascii'))
