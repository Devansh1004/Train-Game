import pygame as pg

import config
from track import Node, Track


class RailwayNetwork:
    def __init__(self):
        self.nodes = {}
        self.tracks = {}
        self.adjacency = {}
        self.next_node_id = 1
        self.next_track_id = 1

    def add_node(self, position):
        node = Node(self.next_node_id, pg.Vector2(position))
        self.nodes[node.id] = node
        self.adjacency[node.id] = []
        self.next_node_id += 1
        return node

    def add_track(self, start_node_id, end_node_id, control_points=None):
        if start_node_id == end_node_id:
            return None
        start_node = self.nodes[start_node_id]
        end_node = self.nodes[end_node_id]
        track = Track(self.next_track_id, start_node, end_node, control_points)
        if track.length < config.TRACK_MIN_LENGTH:
            return None
        self.tracks[track.id] = track
        self.adjacency[start_node_id].append(track.id)
        self.adjacency[end_node_id].append(track.id)
        self.next_track_id += 1
        return track

    def split_track(self, track_id, t):
        track = self.tracks[track_id]
        first = track.geometry.curve.specialize(0.0, t)
        second = track.geometry.curve.specialize(t, 1.0)
        if min(first.length, second.length) < config.TRACK_MIN_LENGTH:
            return None
        node = self.add_node(track.geometry.point_at(t))
        self.add_track(track.start_node.id, node.id, first.nodes.T[1:-1].tolist())
        self.add_track(node.id, track.end_node.id, second.nodes.T[1:-1].tolist())
        self.remove_track(track_id)
        return node

    def get_connected_tracks(self, node_id):
        return [self.tracks[track_id] for track_id in self.adjacency[node_id]]

    def find_node_at(self, screen_pos, camera, radius):
        closest_node = None
        closest_distance = radius
        screen_pos = pg.Vector2(screen_pos)
        for node in self.nodes.values():
            node_screen = camera.world_to_screen(node.position)
            distance = node_screen.distance_to(screen_pos)
            if distance <= closest_distance:
                closest_node = node
                closest_distance = distance
        return closest_node

    def draw(self, screen, camera):
        for track in self.tracks.values():
            track.draw(screen, camera)

    @staticmethod
    def closest_on_segment(point, start, end):
        point = pg.Vector2(point)
        start = pg.Vector2(start)
        end = pg.Vector2(end)
        segment = end - start
        length_squared = segment.length_squared()
        if length_squared == 0:
            return point.distance_to(start), 0.0
        t = (point - start).dot(segment) / length_squared
        t = max(0.0, min(1.0, t))
        closest_point = start + t * segment
        return point.distance_to(closest_point), t

    def find_track_at(self, screen_pos, camera, radius):
        hit = self.find_track_point(screen_pos, camera, radius)
        return None if hit is None else hit[0]

    def find_track_point(self, screen_pos, camera, radius):
        closest = None
        closest_distance = float("inf")
        for track in self.tracks.values():
            hit_radius = max(radius, track.outer_width * camera.zoom / 2)
            world = camera.screen_to_world(screen_pos)
            margin = hit_radius / camera.zoom
            xs = [p.x for p in track.geometry.control_points]
            ys = [p.y for p in track.geometry.control_points]
            if not (
                min(xs) - margin <= world.x <= max(xs) + margin
                and min(ys) - margin <= world.y <= max(ys) + margin
            ):
                continue
            points = [camera.world_to_screen(p) for p in track.geometry.sample_points()]
            for i, (start, end) in enumerate(zip(points[:-1], points[1:])):
                distance, along = self.closest_on_segment(screen_pos, start, end)
                if distance <= hit_radius and distance < closest_distance:
                    closest = (track, (i + along) / (len(points) - 1))
                    closest_distance = distance
        return closest

    def remove_track(self, track_id):
        if track_id not in self.tracks:
            return
        track = self.tracks.pop(track_id)
        node_ids = [track.start_node.id, track.end_node.id]
        for node_id in node_ids:
            self.adjacency[node_id].remove(track_id)
            self.remove_node_if_unused(node_id)

    def remove_node_if_unused(self, node_id):
        if not self.adjacency[node_id]:
            del self.adjacency[node_id]
            del self.nodes[node_id]
