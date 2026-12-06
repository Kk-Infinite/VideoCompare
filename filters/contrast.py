NAME = "高对比度"
LUT = [max(0, min(255, round((value - 128) * 1.7 + 128))) for value in range(256)] * 3


def apply(image):
    return image.point(LUT)
