import io
import os
import tempfile
import unittest

from flask import Flask
from PIL import Image
from werkzeug.datastructures import FileStorage

from routes.equipment_uploads import save_equipment_photo, remove_equipment_photo


class FakeService:
    def __init__(self):
        self.image = ""

    def set_equipment_image(self, equipment_id, filename):
        previous = self.image
        self.image = filename or ""
        return previous


class EquipmentPhotoUploads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = Flask(__name__, static_folder=os.path.join(self.tmp.name, "static"))
        self.service = FakeService()
        self.app.config["SERVICE"] = self.service
        self.context = self.app.app_context()
        self.context.push()

    def tearDown(self):
        self.context.pop()
        self.tmp.cleanup()

    def make_upload(self, image_format="PNG", filename="equipment.png"):
        buffer = io.BytesIO()
        Image.new("RGB", (24, 24), "blue").save(buffer, format=image_format)
        buffer.seek(0)
        return FileStorage(stream=buffer, filename=filename)

    def test_valid_photo_is_saved_and_associated_with_equipment_id(self):
        filename = save_equipment_photo(self.make_upload(), 7)
        path = os.path.join(self.app.static_folder, "uploads", "equipment", filename)
        self.assertTrue(os.path.isfile(path))
        self.assertTrue(filename.startswith("equipment_7_"))
        self.assertEqual(self.service.image, filename)

    def test_replacing_photo_removes_previous_managed_file(self):
        first = save_equipment_photo(self.make_upload(), 7)
        first_path = os.path.join(self.app.static_folder, "uploads", "equipment", first)
        second = save_equipment_photo(self.make_upload("JPEG", "second.jpg"), 7)
        self.assertFalse(os.path.exists(first_path))
        self.assertTrue(os.path.isfile(os.path.join(self.app.static_folder, "uploads", "equipment", second)))
        self.assertEqual(self.service.image, second)

    def test_remove_photo_clears_record_and_file(self):
        filename = save_equipment_photo(self.make_upload(), 7)
        path = os.path.join(self.app.static_folder, "uploads", "equipment", filename)
        remove_equipment_photo(7)
        self.assertEqual(self.service.image, "")
        self.assertFalse(os.path.exists(path))

    def test_fake_image_is_rejected(self):
        upload = FileStorage(stream=io.BytesIO(b"not an image"), filename="fake.png")
        with self.assertRaisesRegex(ValueError, "valid image"):
            save_equipment_photo(upload, 7)

    def test_unsupported_image_format_is_rejected(self):
        upload = self.make_upload("GIF", "animated.gif")
        with self.assertRaisesRegex(ValueError, "Only PNG"):
            save_equipment_photo(upload, 7)

    def test_missing_upload_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "choose an equipment"):
            save_equipment_photo(None, 7)


if __name__ == "__main__":
    unittest.main()
