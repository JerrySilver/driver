import logging
import threading
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class DriverStateClassifier:
    """基于 ResNet18 的驾驶状态分类器（State Farm c0-c9）。"""

    CLASS_NAMES = [f"c{i}" for i in range(10)]
    PHONE_RELATED_CLASSES = {"c1", "c2", "c3", "c4"}

    def __init__(self, model_path: str):
        self._model_path = model_path
        self._model = None
        self._transform = None
        self._device = "cpu"
        self._ready = False
        self._init_error: Optional[str] = None
        self._infer_lock = threading.Lock()

        self._load_model()

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def init_error(self) -> Optional[str]:
        return self._init_error

    def classify(self, bgr_image) -> Optional[dict]:
        """对 BGR 图像进行分类，返回 c0-c9 概率分布。"""
        if not self._ready or self._model is None or self._transform is None:
            return None
        if bgr_image is None:
            return None

        try:
            import cv2
            import torch
        except Exception as exc:  # pragma: no cover - 依赖缺失的兜底
            logger.debug("分类依赖不可用: %s", exc)
            return None

        with self._infer_lock:
            rgb_image = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
            tensor = self._transform(rgb_image).unsqueeze(0).to(self._device)

            with torch.no_grad():
                logits = self._model(tensor)
                probs = torch.softmax(logits, dim=1)[0].detach().cpu()

            top_index = int(probs.argmax().item())
            class_name = self.CLASS_NAMES[top_index]
            confidence = float(probs[top_index].item())
            probabilities = {
                class_id: float(probs[idx].item())
                for idx, class_id in enumerate(self.CLASS_NAMES)
            }

        return {
            "class_name": class_name,
            "confidence": confidence,
            "probabilities": probabilities,
        }

    @classmethod
    def is_phone_related(cls, classification: Optional[dict], threshold: float) -> bool:
        if not classification:
            return False
        class_name = classification.get("class_name")
        try:
            confidence = float(classification.get("confidence", 0.0))
        except (TypeError, ValueError):
            return False
        return class_name in cls.PHONE_RELATED_CLASSES and confidence >= threshold

    def _load_model(self):
        model_path = Path(self._model_path)
        if not model_path.exists():
            self._init_error = f"分类模型文件不存在: {self._model_path}"
            logger.warning(self._init_error)
            return

        try:
            import torch
            from torchvision import models, transforms
        except Exception as exc:  # pragma: no cover - 依赖缺失的兜底
            self._init_error = f"分类依赖加载失败: {exc}"
            logger.warning(self._init_error)
            return

        try:
            model = models.resnet18(weights=None)
            model.fc = torch.nn.Linear(model.fc.in_features, len(self.CLASS_NAMES))

            state_obj = torch.load(str(model_path), map_location="cpu")
            state_dict = self._extract_state_dict(state_obj)
            cleaned_state_dict = {}
            for key, value in state_dict.items():
                new_key = key[7:] if key.startswith("module.") else key
                cleaned_state_dict[new_key] = value

            model.load_state_dict(cleaned_state_dict, strict=False)
            model.eval()

            self._model = model
            self._transform = transforms.Compose(
                [
                    transforms.ToPILImage(),
                    transforms.Resize((224, 224)),
                    transforms.ToTensor(),
                    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
                ]
            )
            self._device = "cpu"
            self._ready = True
            logger.info("ResNet18 分类器已加载: %s", self._model_path)
        except Exception as exc:
            self._init_error = f"分类模型加载失败: {exc}"
            logger.warning(self._init_error)
            self._ready = False

    @staticmethod
    def _extract_state_dict(state_obj):
        if isinstance(state_obj, dict):
            for key in ("state_dict", "model_state_dict", "net", "model"):
                maybe_state = state_obj.get(key)
                if isinstance(maybe_state, dict):
                    return maybe_state
            if all(hasattr(value, "shape") for value in state_obj.values()):
                return state_obj
        raise ValueError("无法识别的模型权重格式")
