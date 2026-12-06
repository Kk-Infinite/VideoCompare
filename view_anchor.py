from bisect import bisect_left

class ViewAnchor:
    def __init__(self):
        self.side = None
        self.active = False
        self.times = []
        self.points = []

    def set_point(self, side, time, point):
        if self.side is None:
            self.side = side
            self.active = True
        if side != self.side:
            return
        index = bisect_left(self.times, time)
        if index < len(self.times) and self.times[index] == time:
            self.points[index] = point
        else:
            self.times.insert(index, time)
            self.points.insert(index, point)

    def point_at(self, time):
        index = bisect_left(self.times, time)
        if index == 0:
            return self.points[0]
        if index == len(self.times):
            return self.points[-1]
        before, after = self.times[index - 1:index + 1]
        weight = (time - before) / (after - before)
        start, end = self.points[index - 1:index + 1]
        return start + (end - start) * weight

    def remove(self, time):
        index = bisect_left(self.times, time)
        if index < len(self.times) and self.times[index] == time:
            self.times.pop(index)
            self.points.pop(index)

    def translate(self, time, target):
        if self.points:
            offset = target - self.point_at(time)
            self.points = [point + offset for point in self.points]
