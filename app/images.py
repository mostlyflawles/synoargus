"""Öppnar bilder från kamerorna med en gräns för måtten, så att en trasig bild inte tar allt minne."""
import io

from PIL import Image

from .i18n import tr

MAX_PIXELS = 50_000_000
MAX_SIDE = 16_000
MAX_RATIO = 12              # bredd/höjd eller höjd/bredd


def open_image(data):
    img = Image.open(io.BytesIO(data))      # läser bara huvudet: måtten är kända innan bilden avkodas
    w, h = img.size
    if w < 8 or h < 8 or w * h > MAX_PIXELS or max(w, h) > MAX_SIDE or max(w, h) > MAX_RATIO * min(w, h):
        raise ValueError(tr("Bilden från kameran har orimliga mått ({w} x {h})", w=w, h=h))
    return img
