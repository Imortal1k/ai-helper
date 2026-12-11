from PIL import Image
import asyncio
import winocr

def extract_text(image_path):
    try:
        img = Image.open(image_path)
        result = asyncio.run(winocr.recognize_pil(img, 'ru-RU'))
        text = " ".join([line.text for line in result.lines])
        return text.strip()
    except Exception as e:
        return f"Ошибка распознавания: {e}"