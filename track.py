from dataclasses import dataclass

import pygame as pg

import config
from geometry import BezierCurve


def draw_geometry(
    screen,
    camera,
    geometry,
    color,
    width=config.TRACK_GAUGE + 2 * config.RAIL_HEAD_WIDTH,
):
    half_width = width * camera.zoom / 2
    hull = [camera.world_to_screen(p) for p in geometry.control_points]
    margin = half_width + 1
    screen_width, screen_height = screen.get_size()
    if (
        max(p.x for p in hull) < -margin
        or min(p.x for p in hull) > screen_width + margin
        or max(p.y for p in hull) < -margin
        or min(p.y for p in hull) > screen_height + margin
    ):
        return
    points = [camera.world_to_screen(p) for p in geometry.sample_points()]
    normals = []
    for i in range(len(points)):
        tangent = points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]
        normal = pg.Vector2(-tangent.y, tangent.x)
        if normal.length_squared() > 0:
            normal.normalize_ip()
        normals.append(normal)

    def outline(offset):
        left = [p + n * offset for p, n in zip(points, normals)]
        right = [p - n * offset for p, n in zip(points, normals)]
        return left + right[::-1]

    pg.draw.polygon(screen, color, outline(max(0, half_width - 0.5)))
    pg.draw.aalines(screen, color, True, outline(half_width))


@dataclass
class Node:
    id: int | None
    position: pg.Vector2


class Track:
    def __init__(self, id, start_node, end_node, control_points=None):
        self.id = id
        self.start_node = start_node
        self.end_node = end_node
        self.control_points = [pg.Vector2(p) for p in (control_points or [])]
        self.gauge = config.TRACK_GAUGE
        self.rail_width = config.RAIL_HEAD_WIDTH
        self.rebuild_geometry()

    def rebuild_geometry(self):
        points = [
            self.start_node.position,
            *self.control_points,
            self.end_node.position,
        ]
        self.geometry = BezierCurve(points)

    @property
    def length(self):
        return self.geometry.length

    @property
    def outer_width(self):
        return self.gauge + 2 * self.rail_width

    def draw(self, screen, camera, color=None):
        color = color or config.TRACK_COLOR
        draw_geometry(screen, camera, self.geometry, color, self.outer_width)
