import hashlib
import io
import posixpath

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

RENDITION_WIDTHS = (320, 640, 1024)
WEBP_QUALITY = 78


def make_renditions(field_file):
    """
    Renders WebP copies of a stored image at RENDITION_WIDTHS, never upscaling.

    Files are named by content hash (``<dir>/r/<sha16>-<w>.webp``), so identical uploads share
    renditions and Caddy can cache them as immutable. Returns the metadata to persist.
    """
    field_file.open('rb')
    try:
        data = field_file.read()
    finally:
        field_file.close()
    checksum = hashlib.sha256(data).hexdigest()
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    if image.mode not in ('RGB', 'RGBA'):
        image = image.convert('RGBA' if 'A' in image.getbands() or 'transparency' in image.info else 'RGB')
    width, height = image.size

    # An image narrower than the smallest width still gets one rendition at its own size.
    widths = [w for w in RENDITION_WIDTHS if w <= width] or [width]
    storage = field_file.storage
    directory = posixpath.join(posixpath.dirname(field_file.name), 'r')
    renditions = {}
    for target in widths:
        name = posixpath.join(directory, f'{checksum[:16]}-{target}.webp')
        if not storage.exists(name):
            resized = image if target == width else image.resize(
                (target, max(1, round(height * target / width))), Image.Resampling.LANCZOS,
            )
            buffer = io.BytesIO()
            resized.save(buffer, 'WEBP', quality=WEBP_QUALITY, method=6)
            name = storage.save(name, ContentFile(buffer.getvalue()))
        renditions[str(target)] = name
    return {
        'source': field_file.name,
        'width': width,
        'height': height,
        'checksum': checksum,
        'renditions': renditions,
    }


def refresh_renditions(instance, image_field, renditions_field):
    """
    Regenerates renditions after save when the image changed, writing with .update() so the
    save signals (and revalidation) are not fired a second time.
    """
    field_file = getattr(instance, image_field)
    current = getattr(instance, renditions_field) or {}
    if not field_file:
        if current:
            setattr(instance, renditions_field, {})
            type(instance)._default_manager.filter(pk=instance.pk).update(**{renditions_field: {}})
        return None
    if current.get('source') == field_file.name:
        return None
    meta = make_renditions(field_file)
    setattr(instance, renditions_field, meta)
    type(instance)._default_manager.filter(pk=instance.pk).update(**{renditions_field: meta})
    return meta
