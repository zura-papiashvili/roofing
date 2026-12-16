"""Convert staff-uploaded images to bounded, metadata-free JPEGs."""
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
from django.core.exceptions import ValidationError

def prepare_photo(upload):
    if upload.size > 8 * 1024 * 1024:
        raise ValidationError("ფოტოს ზომა არ უნდა აღემატებოდეს 8 MB-ს.")
    try:
        with Image.open(upload) as image:
            if image.format not in ("JPEG", "PNG", "WEBP") or image.width * image.height > 25000000:
                raise ValueError("Unsupported image")
            image = ImageOps.exif_transpose(image)
            image.thumbnail((1600, 1600))
            if "A" in image.getbands() or "transparency" in image.info:
                rgba = image.convert("RGBA")
                rgb = Image.new("RGB", rgba.size, "white")
                rgb.paste(rgba, mask=rgba.getchannel("A"))
            else:
                rgb = image.convert("RGB")
            for quality in (85, 70, 55, 40):
                output = BytesIO()
                rgb.save(output, "JPEG", quality=quality, optimize=True)
                if output.tell() <= 400 * 1024:
                    return output.getvalue()
            raise ValueError("Image too large")
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        raise ValidationError("ატვირთეთ JPG, PNG ან WebP ფორმატის მოქმედი ფოტო.")
