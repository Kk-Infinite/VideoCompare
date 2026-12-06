NAME = "暗部提升"
LUT = [round(255 * (value / 255) ** 0.52) for value in range(256)] * 3


def apply(image):
    return image.point(LUT)
