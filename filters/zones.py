NAME = "亮度分区"
LUT = [round((value // 32) * 255 / 7) for value in range(256)]


def apply(image):
    return image.convert("L").point(LUT)
