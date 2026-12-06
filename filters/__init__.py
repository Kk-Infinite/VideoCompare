from PIL import Image
from PySide6.QtGui import QImage

from . import grayscale, invert, contrast, shadows, zones, edges

OPERATIONS = (grayscale, invert, contrast, shadows, zones, edges)
FILTERS = ("原画", *(operation.NAME for operation in OPERATIONS))


def filtered_image(image, mode):
    if not mode:
        return image
    rgb = image.convertToFormat(QImage.Format.Format_RGB888)
    source = Image.frombytes("RGB", (rgb.width(), rgb.height()), rgb.constBits(), "raw", "RGB", rgb.bytesPerLine())
    result = OPERATIONS[mode - 1].apply(source)
    pixel_format = QImage.Format.Format_Grayscale8 if result.mode == "L" else QImage.Format.Format_RGB888
    stride = result.width * len(result.getbands())
    output = QImage(result.tobytes(), result.width, result.height, stride, pixel_format).copy()
    if image.hasAlphaChannel():
        output.setAlphaChannel(image.convertToFormat(QImage.Format.Format_Alpha8))
    return output
