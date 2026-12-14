from dataclasses import dataclass

import pygame as pg

import config
from geometry import BezierCurve


@dataclass
class Node:
    id: int
    position: pg.Vector2


class Track:
    def __init__(self, id, start_node, end_node, control_points=None):
        self.id = id
        self.start_node = start_node
        self.end_node = end_node
        self.control_points = [pg.Vector2(p) for p in (control_points or [])]
        self.gauge = config.TRACK_GAUGE
        self.rail_width = config.RAIL_HEAD_WIDTH
        self.geometry = BezierCurve([0, 0])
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
        points = self.geometry.sample_points()
        if len(points) < 2:
            return
        screen_width = self.outer_width * camera.zoom
        screen_points = [camera.world_to_screen(p) for p in points]
        pg.draw.lines(screen, color, False, screen_points, max(1, round(screen_width)))
