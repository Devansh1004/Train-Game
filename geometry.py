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
        self.t_values = np.linspace(0, 1, 1000)

        self.sample_points_var = self.curve.evaluate_multi(self.t_values).T

        segment_lengths = np.linalg.norm(np.diff(self.sample_points_var, axis=0), axis=1)

        self.cumulative_lengths = np.concatenate([[0.0], np.cumsum(segment_lengths)])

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

    def build_arc_length_table(self, num_samples=1000):
        self.t_values = np.linspace(0, 1, num_samples)
        points = self.curve.evaluate_multi(self.t_values).T
        segment_lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
        self.cumulative_lengths = np.concatenate([[0.0], np.cumsum(segment_lengths)])
        if self.cumulative_lengths[-1] > 0:
            self.cumulative_lengths *= self.curve.length / self.cumulative_lengths[-1]

    def t_at_distance(self, distance):
        distance = np.clip(distance, 0.0, self.cumulative_lengths[-1])
        return float(np.interp(distance, self.cumulative_lengths, self.t_values))

    def point_at_distance(self, distance):
        t = self.t_at_distance(distance)
        point = self.curve.evaluate(t).flatten()
        return pg.Vector2(point[0], point[1])

    def tangent_at_distance(self, distance):
        t = self.t_at_distance(distance)
        derivative = self.curve.evaluate_hodograph(t).flatten()
        tangent = pg.Vector2(derivative)
        if tangent.length_squared() > 0:
            return tangent.normalize()
        return pg.Vector2(0, 0)
