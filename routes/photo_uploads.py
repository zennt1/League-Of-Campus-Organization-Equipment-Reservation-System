
import os
from uuid import uuid4

from PIL import Image, UnidentifiedImageError
from flask import current_app


ALLOWED_FORMATS = {
    "PNG": ".png",
    "JPEG": ".jpg",
    "WEBP": ".webp",
}


def save_profile_photo(upload, user_id):
    """Validate and save a profile photo without deleting the old one."""

    if upload is None or not upload.filename:
        raise ValueError("Please choose an image to upload.")

    # Validate the actual image content, not just its filename.
    try:
        upload.stream.seek(0)

        with Image.open(upload.stream) as image:
            image_format = image.format

            if image_format not in ALLOWED_FORMATS:
                raise ValueError(
                    "Only PNG, JPG, and WEBP images are allowed."
                )

            image.verify()

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
    ):
        raise ValueError(
            "The uploaded file is not a valid image."
        ) from None

    upload.stream.seek(0)

    extension = ALLOWED_FORMATS[image_format]
    filename = f"profile_{user_id}_{uuid4().hex}{extension}"

    folder = os.path.join(
        current_app.static_folder,
        "uploads",
    )
    os.makedirs(folder, exist_ok=True)

    filepath = os.path.join(folder, filename)

    # Save the verified image.
    upload.save(filepath)

    # Update the user's photo record.
    try:
        current_app.config["SERVICE"].set_photo(
            user_id,
            filename,
        )
    except Exception:
        # Remove only the newly uploaded file if updating fails.
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
        except OSError:
            pass

        raise

    return filename
