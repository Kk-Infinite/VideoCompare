import math

from PySide6.QtCore import QPointF, QRectF


def panes_for(area, count, columns, overlay):
    if overlay:
        return (area,) * count
    columns = min(count, columns or (2 if count <= 4 else 3))
    rows = math.ceil(count / columns)
    panes = []
    for index in range(count):
        row, column = divmod(index, columns)
        row_count = min(columns, count - row * columns)
        width = (area.width() - row_count + 1) / row_count
        height = (area.height() - rows + 1) / rows
        panes.append(QRectF(column * (width + 1), row * (height + 1), width, height))
    return panes


def split_clip(area, side, divider):
    boundary = area.width() * divider
    return QRectF(0, 0, boundary, area.height()) if side == 0 else QRectF(
        boundary, 0, area.width() - boundary, area.height()
    )


def image_bounds(pane, aspect, zoom, pan, anchor=None):
    width = min(pane.width(), pane.height() * aspect) * zoom
    height = width / aspect
    center = pane.center()
    center += QPointF(pan.x() * pane.width(), pan.y() * pane.height())
    if anchor is None:
        anchor = QPointF(0.5, 0.5)
    origin = center - QPointF(anchor.x() * width, anchor.y() * height)
    return QRectF(origin.x(), origin.y(), width, height)
