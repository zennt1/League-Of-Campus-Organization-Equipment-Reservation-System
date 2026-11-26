"""Secure upload and removal helpers for equipment photographs."""
import os
from uuid import uuid4

from PIL import Image, UnidentifiedImageError
from flask import current_app

ALLOWED_FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}


def _folder():
    folder = os.path.join(current_app.static_folder, "uploads", "equipment")
    os.makedirs(folder, exist_ok=True)
    return folder


def validate_equipment_photo(upload):
    if upload is None or not upload.filename:
        raise ValueError("Please choose an equipment photograph.")
    try:
        upload.stream.seek(0)
        with Image.open(upload.stream) as image:
            image_format = image.format
            if image_format not in ALLOWED_FORMATS:
                raise ValueError("Only PNG, JPG, and WEBP images are allowed.")
            image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("The uploaded file is not a valid image.") from None
    upload.stream.seek(0)
    return image_format


def save_equipment_photo(upload, equipment_id):
    image_format = validate_equipment_photo(upload)
    upload.stream.seek(0)
    filename = f"equipment_{equipment_id}_{uuid4().hex}{ALLOWED_FORMATS[image_format]}"
    filepath = os.path.join(_folder(), filename)
    upload.save(filepath)
    try:
        old_filename = current_app.config["SERVICE"].set_equipment_image(equipment_id, filename)
    except Exception:
        try:
            os.remove(filepath)
        except OSError:
            pass
        raise
    # Delete the previous managed file only after the new reference is saved.
    if old_filename and old_filename != filename:
        delete_equipment_photo_file(old_filename)
    return filename


def remove_equipment_photo(equipment_id):
    service = current_app.config["SERVICE"]
    old_filename = service.set_equipment_image(equipment_id, "")
    if old_filename:
        delete_equipment_photo_file(old_filename)


def delete_equipment_photo_file(filename):
    safe_name = os.path.basename(str(filename))
    path = os.path.join(_folder(), safe_name)
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass
