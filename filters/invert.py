from PIL import ImageOps

NAME = "反相"


def apply(image):
    return ImageOps.invert(image)
