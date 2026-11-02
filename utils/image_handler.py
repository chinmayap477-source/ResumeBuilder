from pathlib import Path
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename
import secrets

ALLOWED = {"png", "jpg", "jpeg", "webp"}


def save_photo(file, upload_dir):
    if not file or not file.filename:
        return None
    ext = secure_filename(file.filename).rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED:
        raise ValueError("Choose a PNG, JPG or WebP image.")
    path = Path(upload_dir) / f"{secrets.token_hex(16)}.jpg"
    try:
        image = Image.open(file.stream)
        if image.width * image.height > 20_000_000:
            raise ValueError("Choose an image with fewer than 20 million pixels.")
        image.verify()
        file.stream.seek(0)
        image = Image.open(file.stream).convert("RGB")
        image.thumbnail((900, 900))
        image.save(path, "JPEG", quality=88, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        path.unlink(missing_ok=True)
        raise ValueError("That file is not a readable image.") from exc
    return path.name
