import bezier
import numpy as np
import pygame as pg


class BezierCurve:
    def __init__(self, control_points):
        self.control_points = [pg.Vector2(p) for p in control_points]
        if len(self.control_points) < 2:
            raise ValueError("At least two control points required")
        nodes = np.asfortranarray(
            [tuple(p) for p in self.control_points], dtype=np.float64
        ).T
        self.curve = bezier.Curve(
            np.asfortranarray(nodes), degree=len(self.control_points) - 1
        )

    @property
    def degree(self):
        return self.curve.degree

    @property
    def length(self):
        return self.curve.length

    def point_at(self, t):
        return pg.Vector2(self.curve.evaluate(t).ravel())

    def derivative_at(self, t):
        return pg.Vector2(self.curve.evaluate_hodograph(t).ravel())

    def tangent_at(self, t):
        derivative = self.derivative_at(t)
        if derivative.length_squared() == 0:
            return pg.Vector2(0, 0)
        return derivative.normalize()

    def sample_points(self, count=200):
        points = self.curve.evaluate_multi(np.linspace(0, 1, count)).T
        return [pg.Vector2(float(p[0]), float(p[1])) for p in points]
