import io
import logging
from pathlib import Path

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, features

logger = logging.getLogger(__name__)

# Widths for product cards and phone-sized detail views. The main image
# (up to 1200px) covers larger screens and the zoom view.
VARIANT_WIDTHS = (320, 640)
MAIN_MAX_WIDTH = 1200
WEBP_QUALITY = 80
AVIF_QUALITY = 55


def _normalise(img):
    img = ImageOps.exif_transpose(img)
    # Keep transparency when converting palette or alpha-bearing images.
    if 'A' in img.getbands() or 'transparency' in img.info:
        return img.convert('RGBA')
    if img.mode != 'RGB':
        return img.convert('RGB')
    return img


def _resize(img, width):
    if img.width <= width:
        return img
    return img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)


def _encode(img, fmt):
    buffer = io.BytesIO()
    if fmt == 'avif':
        img.save(buffer, format='AVIF', quality=AVIF_QUALITY, speed=6)
    else:
        img.save(buffer, format='WEBP', quality=WEBP_QUALITY, method=6)
    buffer.seek(0)
    return buffer


def avif_supported():
    return bool(features.check('avif'))


def optimize_image(image_file, max_width=MAIN_MAX_WIDTH, quality=WEBP_QUALITY):
    img = _normalise(Image.open(image_file))
    img = _resize(img, max_width)

    buffer = io.BytesIO()
    img.save(buffer, format='WEBP', quality=quality, method=6)
    buffer.seek(0)

    original_name = Path(image_file.name).stem
    return buffer, f"{original_name}.webp"


def build_variants(source, storage, main_name):
    """Write smaller WebP and AVIF copies of a product image next to it.

    `source` is a readable file holding the original (or the optimised main)
    image; `main_name` is the stored name of the main image. Returns the
    metadata kept on ProductImage.variants.
    """
    img = _normalise(Image.open(source))
    img = _resize(img, MAIN_MAX_WIDTH)
    stem = Path(main_name).stem
    formats = ('webp', 'avif') if avif_supported() else ('webp',)
    files = {fmt: {} for fmt in formats}

    widths = [w for w in VARIANT_WIDTHS if w < img.width]
    for fmt in formats:
        # WebP already has the full-size main image; AVIF needs its own copy.
        for width in widths + ([img.width] if fmt == 'avif' else []):
            name = storage.save(
                f'products/variants/{stem}-w{width}.{fmt}',
                ContentFile(_encode(_resize(img, width), fmt).read()),
            )
            files[fmt][str(width)] = name
    return {'width': img.width, 'height': img.height, **files}


def variant_names(variants):
    return [
        name
        for fmt in ('webp', 'avif')
        for name in (variants or {}).get(fmt, {}).values()
    ]


def delete_variants(storage, variants):
    for name in variant_names(variants):
        try:
            storage.delete(name)
        except Exception:
            logger.warning('Could not delete product image variant %s', name, exc_info=True)
