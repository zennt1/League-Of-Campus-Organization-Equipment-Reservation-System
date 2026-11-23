
import io
import os
import tempfile
import unittest

from flask import Flask
from PIL import Image
from werkzeug.datastructures import FileStorage

from routes.photo_uploads import save_profile_photo


class FakeService:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail
        self.saved_photo = None

    def set_photo(self, user_id, filename):
        if self.should_fail:
            raise RuntimeError("Simulated service failure")

        self.saved_photo = (user_id, filename)


class ProfilePhotoUploads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

        self.upload_folder = os.path.join(
            self.tmp.name, "static", "uploads"
        )
        os.makedirs(self.upload_folder)

        self.app = Flask(
            __name__,
            static_folder=os.path.join(self.tmp.name, "static"),
        )
        self.service = FakeService()
        self.app.config["SERVICE"] = self.service

        self.context = self.app.app_context()
        self.context.push()

    def tearDown(self):
        self.context.pop()
        self.tmp.cleanup()

    def make_upload(self, image_format, filename):
        buffer = io.BytesIO()
        Image.new("RGB", (20, 20), "blue").save(
            buffer, format=image_format
        )
        buffer.seek(0)

        return FileStorage(
            stream=buffer,
            filename=filename,
        )

    def test_valid_image_formats_are_saved(self):
        formats = [
            ("PNG", "photo.png", ".png"),
            ("JPEG", "photo.jpg", ".jpg"),
            ("WEBP", "photo.webp", ".webp"),
        ]

        for image_format, original_name, extension in formats:
            with self.subTest(format=image_format):
                upload = self.make_upload(
                    image_format, original_name
                )

                filename = save_profile_photo(upload, 2)
                filepath = os.path.join(
                    self.upload_folder, filename
                )

                self.assertTrue(os.path.isfile(filepath))
                self.assertTrue(filename.endswith(extension))
                self.assertEqual(
                    self.service.saved_photo,
                    (2, filename),
                )

                with Image.open(filepath) as image:
                    self.assertEqual(image.format, image_format)

    def test_fake_image_file_is_rejected(self):
        upload = FileStorage(
            stream=io.BytesIO(b"This is not an image"),
            filename="fake.png",
        )

        with self.assertRaisesRegex(ValueError, "valid image"):
            save_profile_photo(upload, 2)

    def test_unsupported_gif_is_rejected(self):
        upload = self.make_upload("GIF", "animation.gif")

        with self.assertRaisesRegex(ValueError, "Only PNG"):
            save_profile_photo(upload, 2)

    def test_missing_upload_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "choose an image"):
            save_profile_photo(None, 2)

    def test_failed_service_update_removes_new_file(self):
        old_photo = os.path.join(
            self.upload_folder, "old_photo.png"
        )

        with open(old_photo, "wb") as file:
            file.write(b"existing photo")

        self.service.should_fail = True
        upload = self.make_upload("PNG", "new.png")

        with self.assertRaises(RuntimeError):
            save_profile_photo(upload, 2)

        files = os.listdir(self.upload_folder)

        self.assertEqual(files, ["old_photo.png"])
        self.assertTrue(os.path.isfile(old_photo))

    def test_successful_upload_preserves_old_photo(self):
        old_photo = os.path.join(
            self.upload_folder, "old_photo.png"
        )

        with open(old_photo, "wb") as file:
            file.write(b"existing photo")

        upload = self.make_upload("PNG", "new.png")
        save_profile_photo(upload, 2)

        self.assertTrue(os.path.isfile(old_photo))


if __name__ == "__main__":
    unittest.main()
