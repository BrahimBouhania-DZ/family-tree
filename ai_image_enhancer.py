import os
import cv2
import numpy as np
from PIL import Image

try:
    import onnxruntime as ort
    ONNX_AVAILABLE = True
except ImportError:
    ONNX_AVAILABLE = False

MODEL_PATH = os.path.join("models", "ai", "ColorizeArtistic_gen.onnx")

class ImageColorizerONNX:
    def __init__(self, model_path=MODEL_PATH):
        self.model_path = model_path
        self.session = None
        self._load_model()

    def _load_model(self):
        if not ONNX_AVAILABLE:
            raise RuntimeError("مكتبة onnxruntime غير مثبتة. الرجاء تثبيتها.")
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"نموذج الذكاء الاصطناعي غير موجود في {self.model_path}. الرجاء تشغيل download_ai_models.py")
        
        # الاعتماد على المعالج المحلي CPU Provider
        providers = ['CPUExecutionProvider']
        self.session = ort.InferenceSession(self.model_path, providers=providers)
        
        # جلب تفاصيل طبقات الإدخال من النموذج
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

    def preprocess(self, pil_img, render_factor=35):
        """
        معالجة الصورة قبل إرسالها للنموذج
        render_factor: رقم يحدد دقة التلوين (عادة بين 10 إلى 45)
        الحجم يكون render_factor * 16
        """
        # تحويل من PIL إلى OpenCV BGR
        img_cv = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        
        # حساب الحجم الجديد
        target_size = render_factor * 16
        h, w = img_cv.shape[:2]
        
        # تغيير الحجم
        img_resized = cv2.resize(img_cv, (target_size, target_size), interpolation=cv2.INTER_CUBIC)
        
        # تحويل لـ RGB وتطبيع للقيم بين 0 و 1
        img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB)
        img_normalized = img_rgb.astype(np.float32) / 255.0
        
        # تطبيع Imagenet
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        img_normalized = (img_normalized - mean) / std
        
        # تحويل التنسيق من HWC إلى NCHW
        img_transposed = np.transpose(img_normalized, (2, 0, 1))
        img_tensor = np.expand_dims(img_transposed, axis=0)
        
        return img_tensor, img_cv

    def postprocess(self, output_tensor, original_cv_img):
        """
        معالجة مخرجات النموذج لدمج الألوان مع تفاصيل الصورة الأصلية
        """
        # تحويل من NCHW إلى HWC
        out_img = np.squeeze(output_tensor)
        out_img = np.transpose(out_img, (1, 2, 0))
        
        # عكس تطبيع Imagenet
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        out_img = (out_img * std) + mean
        out_img = np.clip(out_img, 0.0, 1.0)
        
        # تحويل القيم لـ 0-255
        out_img_8u = (out_img * 255.0).astype(np.uint8)
        
        # إرجاع الحجم الأصلي
        h, w = original_cv_img.shape[:2]
        out_resized = cv2.resize(out_img_8u, (w, h), interpolation=cv2.INTER_CUBIC)
        
        # تحويل لـ LAB لدمج إضاءة الصورة الأصلية مع ألوان النموذج
        orig_lab = cv2.cvtColor(original_cv_img, cv2.COLOR_BGR2LAB)
        color_lab = cv2.cvtColor(out_resized, cv2.COLOR_RGB2LAB)
        
        # L من الصورة الأصلية (للحفاظ على الدقة والتباين)
        # A, B من الصورة الملونة بالذكاء الاصطناعي
        final_lab = np.zeros_like(orig_lab)
        final_lab[:, :, 0] = orig_lab[:, :, 0]
        final_lab[:, :, 1] = color_lab[:, :, 1]
        final_lab[:, :, 2] = color_lab[:, :, 2]
        
        # تحويل مرة أخرى لـ RGB
        final_bgr = cv2.cvtColor(final_lab, cv2.COLOR_LAB2BGR)
        final_rgb = cv2.cvtColor(final_bgr, cv2.COLOR_BGR2RGB)
        
        return Image.fromarray(final_rgb)

    def colorize(self, pil_img, render_factor=35):
        if not self.session:
            raise RuntimeError("النموذج غير محمل")
            
        # التأكد من أن الصورة RGB
        if pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")
            
        input_tensor, orig_cv_img = self.preprocess(pil_img, render_factor)
        
        # التشغيل في ONNX Runtime
        outputs = self.session.run([self.output_name], {self.input_name: input_tensor})
        
        # معالجة النتائج
        result_img = self.postprocess(outputs[0], orig_cv_img)
        return result_img
