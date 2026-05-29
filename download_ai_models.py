import os
import urllib.request
import hashlib
import sys

# الرابط التالي لنموذج ONNX الخاص بـ DeOldify
# ملاحظة: في حال توقف الرابط يمكنك البحث عن "DeOldify ONNX model" في HuggingFace وتحديثه هنا
MODEL_URL = "https://huggingface.co/simon3000/deoldify-onnx/resolve/main/ColorizeArtistic_gen.onnx"
MODEL_FILENAME = "ColorizeArtistic_gen.onnx"
MODELS_DIR = "models/ai"

def check_md5(file_path, expected_md5):
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest() == expected_md5

def download_file(url, dest_path):
    print(f"جاري تنزيل نموذج الذكاء الاصطناعي من: {url}")
    print("قد يستغرق التنزيل بعض الوقت (حجم النموذج حوالي 800 ميجابايت)...")
    
    class DownloadProgressBar(urllib.request.FancyURLopener):
        def http_error_default(self, url, fp, errcode, errmsg, headers):
            if errcode == 403:
                raise ValueError("403 Forbidden")
            return super().http_error_default(url, fp, errcode, errmsg, headers)
            
    def reporthook(count, block_size, total_size):
        if total_size > 0:
            percent = int(count * block_size * 100 / total_size)
            sys.stdout.write(f"\rالتنزيل: {percent}%")
            sys.stdout.flush()

    try:
        urllib.request.urlretrieve(url, dest_path, reporthook=reporthook)
        print("\nتم التنزيل بنجاح!")
    except Exception as e:
        print(f"\nحدث خطأ أثناء التنزيل: {e}")
        print("يمكنك تنزيل النموذج يدوياً من الرابط وضعه في مجلد models/ai/")

def main():
    os.makedirs(MODELS_DIR, exist_ok=True)
    model_path = os.path.join(MODELS_DIR, MODEL_FILENAME)
    
    if os.path.exists(model_path):
        print(f"النموذج موجود مسبقاً في: {model_path}")
        # يمكنك إضافة فحص الـ MD5 هنا للتأكد من سلامة الملف
        return
        
    download_file(MODEL_URL, model_path)

if __name__ == "__main__":
    main()
