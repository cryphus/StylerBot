import openai
import requests
from pathlib import Path
from typing import Optional
from config import OPENAI_API_KEY
from PIL import Image, ImageOps
import base64
import io

class OpenAIClient:
    def __init__(self):
        if not OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY не установлен")
        openai.api_key = OPENAI_API_KEY
        self.client = openai.OpenAI()

    def generate_outfit_image(self,
                              user_photo_path: str,
                              product_image_path: str,
                              style: str = None) -> Optional[str]:
        """
        Заменяет одежду на человеке на основе описания из GPT-4o (с vision),
        используя локальный файл товара. Возвращает путь к результату.
        """
        try:
            print(f"👤 Фото пользователя: {user_photo_path}")
            print(f"🛍️ Путь к фото товара: {product_image_path}")

            # 1) Загружаем фото пользователя и корректируем ориентацию
            img = Image.open(user_photo_path)
            img = ImageOps.exif_transpose(img)
            print(f"📏 Размер фото пользователя: {img.size}")

            # 2) Сохраняем его во временную папку и готовим «белую» маску
            tmp = Path("temp")
            tmp.mkdir(exist_ok=True)
            user_path = tmp / "user_corrected.png"
            mask_path = tmp / "mask_full.png"
            img.save(user_path, format="PNG")
            full_mask = Image.new("RGBA", img.size, (255, 255, 255, 255))
            full_mask.save(mask_path, format="PNG")

            # 3) Кодируем файл товара в base64
            with open(product_image_path, "rb") as pf:
                prod_bytes = pf.read()

            # Определяем MIME-тип
            file_ext = Path(product_image_path).suffix.lstrip(".").lower()
            mime_type = {
                'webp': 'image/webp',
                'jpg': 'image/jpeg', 'jpeg': 'image/jpeg',
                'png': 'image/png'
            }.get(file_ext, f"image/{file_ext}")

            # Конвертируем webp в PNG для совместимости
            if file_ext == "webp":
                print("🔄 Конвертирую webp в PNG для лучшей совместимости...")
                prod_img = Image.open(product_image_path)
                if prod_img.mode in ('RGBA', 'LA', 'P'):
                    prod_img = prod_img.convert('RGB')
                buffer = io.BytesIO()
                prod_img.save(buffer, format='PNG')
                prod_bytes = buffer.getvalue()
                mime_type = "image/png"
                file_ext = "png"
                print("✅ Конвертация завершена")

            prod_b64 = base64.b64encode(prod_bytes).decode()
            image_data_uri = f"data:{mime_type};base64,{prod_b64}"

            # 4) Получаем описание одежды от GPT-4o с vision
            # Формируем единое сообщение: текст + изображение
            system_msg = {
                "role": "system",
                "content": (
                    "Ты — эксперт в описании одежды. "
                    "Подробно опиши фасон, цвет, материал и все детали этой вещи."
                )
            }
            user_msg = {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Опиши одежду на этом изображении. Описывай так, будто по твоему описанию будут повторять этот образ. Важно, чтобы описание было максимально подробным и детальным."},
                    {"type": "image_url", "image_url": {"url": image_data_uri}}
                ]
            }

            print("📤 Отправляю запрос к GPT-4o с текстом и картинкой...")
            desc_resp = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[system_msg, user_msg]
            )
            outfit_description = desc_resp.choices[0].message.content.strip()
            print("📝 Описание одежды из GPT-4o:", outfit_description)

            # 5) Формируем prompt для inpainting
            style_prompt = ""
            if style:
                style_descriptions = {
                    "свидание": "создай романтичный и элегантный образ для свидания",
                    "офис": "создай деловой и профессиональный образ для офиса",
                    "учеба": "создай комфортный и практичный образ для учебы",
                    "прогулка": "создай стильный и удобный образ для прогулки"
                }
                style_prompt = f" {style_descriptions.get(style, '')}."
            
            prompt = (
                f"{outfit_description}. "
                "Возьми часть вещей из этого наряда, описание которого я приложил, и составь с ним стильный современный образ. Примени этот образ на человека, фото которого я приложил "
                "сохрани всё остальное без изменений: лицо, прическу, позу, фон и освещение. Обязательно повтори лицо точь-в-точь. Используй стиль реализм"
                "Размести человека во весь рост, не обрезай его."
            )

            # 6) Вызываем images.edit (inpainting)
            with open(user_path, "rb") as user_f, open(mask_path, "rb") as mask_f:
                edit_resp = self.client.images.edit(
                    model="gpt-image-1",
                    image=user_f,
                    mask=mask_f,
                    prompt=prompt,
                    n=1,
                    size="1024x1536"
                )
            print("Complete generation")

            # 7) Сохраняем результат
            data = edit_resp.data[0]
            if getattr(data, "url", None):
                img_bytes = requests.get(data.url).content
            elif getattr(data, "b64_json", None):
                img_bytes = base64.b64decode(data.b64_json)
            else:
                raise RuntimeError(f"API не вернул изображение, пришло: {data}")

            out_path = tmp / "edited_outfit.png"
            out_path.write_bytes(img_bytes)

            # 8) Удаляем временные файлы
            user_path.unlink()
            mask_path.unlink()

            return str(out_path)

        except Exception as e:
            print(f"Ошибка при генерации изображения образа: {e}")
            return None
