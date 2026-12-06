from PIL import ImageFilter

NAME = "边缘检测"


def apply(image):
    result = image.convert("L").filter(ImageFilter.FIND_EDGES)
    # The kernel does not evaluate the outermost pixels.
    w, h = result.size
    for edge in ((0, 0, w, 1), (0, h - 1, w, h), (0, 0, 1, h), (w - 1, 0, w, h)):
        result.paste(0, edge)
    return result
