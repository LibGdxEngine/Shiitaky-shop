import io
import shutil
import tempfile
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image


def png_upload(width=1500, height=1000, name='photo.png'):
    buffer = io.BytesIO()
    Image.new('RGB', (width, height), (120, 80, 40)).save(buffer, 'PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


class TempMediaMixin:
    """
    Points MEDIA_ROOT at a throwaway directory for the test class.
    """

    @classmethod
    def setUpClass(cls):
        cls._media_root = tempfile.mkdtemp(prefix='store-test-media-')
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_root)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media_root, ignore_errors=True)


class NoEnqueueMixin:
    """
    Keeps committed-callback tests from reaching a Celery broker.
    """

    def setUp(self):
        super().setUp()
        patcher = mock.patch('product.store.revalidation._enqueue')
        self.enqueue = patcher.start()
        self.addCleanup(patcher.stop)


# Admin pages call {% static %}; the manifest storage needs collectstatic, which tests skip.
plain_static_storage = override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
