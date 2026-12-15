import pygame as pg

import config
from signals import Signal, signal_pose
from track import Node, Track


class RailwayNetwork:
    def __init__(self):
        self.nodes = {}
        self.tracks = {}
        self.adjacency = {}
        self.switch_choice = {}
        self.signals = {}
        self.next_signal_id = 1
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
        cut = track.geometry.distance_at(t)
        before = self.add_track(
            track.start_node.id, node.id, first.nodes.T[1:-1].tolist()
        )
        after = self.add_track(
            node.id, track.end_node.id, second.nodes.T[1:-1].tolist()
        )
        for signal in self.signals_on(track_id):
            if signal.distance < cut:
                signal.track_id = before.id
            else:
                signal.track_id = after.id
                signal.distance -= cut
        self.remove_track(track_id)
        return node

    def signals_on(self, track_id):
        return [s for s in self.signals.values() if s.track_id == track_id]

    def add_signal(self, track_id, distance, direction):
        signal = Signal(self.next_signal_id, track_id, distance, direction)
        self.signals[signal.id] = signal
        self.next_signal_id += 1
        return signal

    def first_signal_ahead(self, track, direction, after=None):
        ahead = [
            s
            for s in self.signals_on(track.id)
            if s.direction == direction
            and (after is None or (s.distance - after) * direction > 0)
        ]
        return min(ahead, key=lambda s: s.distance * direction, default=None)

    def next_signal(self, signal):
        track, direction = self.tracks[signal.track_id], signal.direction
        found = self.first_signal_ahead(track, direction, signal.distance)
        seen = set()
        while found is None:
            if (track.id, direction) in seen:
                return None
            seen.add((track.id, direction))
            node = track.end_node if direction == 1 else track.start_node
            arriving = self.leaving_direction(track, node)
            exits = [
                t
                for t in self.get_connected_tracks(node.id)
                if t is not track
                and self.leaving_direction(t, node).dot(arriving) < -1 + 1e-6
            ]
            if not exits:
                return None
            group = next((g for g in self.switch_groups(node) if exits[0] in g), None)
            track = self.selected_out_track(node, group) if group else exits[0]
            direction = 1 if track.start_node is node else -1
            found = self.first_signal_ahead(track, direction)
        return found

    def signal_aspect(self, signal, depth=0):
        if signal.stop:
            return "red"
        if depth >= 3:
            return "green"
        following = self.next_signal(signal)
        if following is None:
            return "yellow"
        return {"red": "yellow", "yellow": "double_yellow"}.get(
            self.signal_aspect(following, depth + 1), "green"
        )

    def find_signal_at(self, screen_pos, camera, radius):
        screen_pos = pg.Vector2(screen_pos)
        closest, closest_distance = None, radius
        for signal in self.signals.values():
            base, _ = signal_pose(camera, self.tracks[signal.track_id], signal)
            distance = base.distance_to(screen_pos)
            if distance <= closest_distance:
                closest, closest_distance = signal, distance
        return closest

    def get_connected_tracks(self, node_id):
        return [self.tracks[track_id] for track_id in self.adjacency[node_id]]

    @staticmethod
    def leaving_direction(track, node):
        t, sign = (0.0, -1) if track.start_node is node else (1.0, 1)
        return track.geometry.tangent_at(t) * sign

    @staticmethod
    def directions_are_smooth(directions):
        if len(directions) < 2:
            return True
        return all(
            any(d.dot(o) < -1 + 1e-6 for o in directions if o is not d)
            for d in directions
        )

    def node_is_smooth(self, node_id):
        node = self.nodes[node_id]
        return self.directions_are_smooth(
            [
                self.leaving_direction(track, node)
                for track in self.get_connected_tracks(node_id)
            ]
        )

    def switch_groups(self, node):
        groups = []
        for track in sorted(self.get_connected_tracks(node.id), key=lambda t: t.id):
            direction = self.leaving_direction(track, node)
            for group in groups:
                if direction.dot(group[0][1]) > 1 - 1e-6:
                    group.append((track, direction))
                    break
            else:
                groups.append([(track, direction)])
        return [[track for track, _ in group] for group in groups if len(group) > 1]

    def selected_out_track(self, node, group):
        chosen = self.switch_choice.get((node.id, group[0].id))
        return next((track for track in group if track.id == chosen), group[0])

    def cycle_switch(self, node, group):
        current = group.index(self.selected_out_track(node, group))
        following = group[(current + 1) % len(group)]
        self.switch_choice[(node.id, group[0].id)] = following.id

    def node_motion_line(self, node):
        line = None
        node_joined = len(self.adjacency[node.id]) > 1
        for track in self.get_connected_tracks(node.id):
            far = track.end_node if track.start_node is node else track.start_node
            far_joined = len(self.adjacency[far.id]) > 1
            handles = len(track.control_points)
            if handles == 0 and (far_joined or node_joined):
                candidate = (far.position, node.position - far.position)
            elif handles == 1 and far_joined:
                candidate = (node.position, track.control_points[0] - far.position)
            else:
                continue
            if candidate[1].length_squared() == 0:
                continue
            if line is None:
                line = candidate
                continue
            first, second = line[1].normalize(), candidate[1].normalize()
            offset = candidate[0] - line[0]
            if abs(first.cross(second)) > 1e-9 or abs(offset.cross(first)) > 1e-6:
                return node.position, pg.Vector2()
        return line

    def project_node_position(self, node, target):
        line = self.node_motion_line(node)
        if line is None:
            return target
        origin, direction = line
        if direction.length_squared() == 0:
            return node.position.copy()
        direction = direction.normalize()
        return origin + direction * (target - origin).dot(direction)

    def move_node(self, node, position):
        delta = position - node.position
        tracks = self.get_connected_tracks(node.id)
        for track in tracks:
            if track.control_points:
                index = 0 if track.start_node is node else -1
                track.control_points[index] = track.control_points[index] + delta
        node.position = pg.Vector2(position)
        for track in tracks:
            track.rebuild_geometry()

    def move_is_valid(self, node, limits, enforce):
        for track in self.get_connected_tracks(node.id):
            if track.length < config.TRACK_MIN_LENGTH:
                return False
            if track.geometry.min_radius < limits[track.id]:
                return False
        return all(self.node_is_smooth(node_id) for node_id in enforce)

    def merge_is_valid(self, node, other, limits, enforce):
        directions = []
        for keep, gone in ((node, other), (other, node)):
            for track in self.get_connected_tracks(keep.id):
                if gone in (track.start_node, track.end_node):
                    continue
                if keep is node and (
                    track.length < config.TRACK_MIN_LENGTH
                    or track.geometry.min_radius < limits[track.id]
                ):
                    return False
                directions.append(self.leaving_direction(track, keep))
        if not self.directions_are_smooth(directions):
            return False
        return all(
            self.node_is_smooth(node_id)
            for node_id in enforce
            if node_id not in (node.id, other.id)
        )

    def merge_nodes(self, node, other):
        for track_id in list(self.adjacency[node.id]):
            track = self.tracks[track_id]
            if other in (track.start_node, track.end_node):
                del self.tracks[track_id]
                for signal in self.signals_on(track_id):
                    del self.signals[signal.id]
                self.adjacency[other.id].remove(track_id)
                continue
            if track.start_node is node:
                track.start_node = other
            else:
                track.end_node = other
            self.adjacency[other.id].append(track_id)
            track.rebuild_geometry()
        del self.adjacency[node.id]
        del self.nodes[node.id]
        self.remove_node_if_unused(other.id)

    def find_node_at(self, screen_pos, camera, radius, exclude=None):
        closest_node = None
        closest_distance = radius
        screen_pos = pg.Vector2(screen_pos)
        for node in self.nodes.values():
            if node is exclude:
                continue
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
        for signal in self.signals_on(track_id):
            del self.signals[signal.id]
        node_ids = [track.start_node.id, track.end_node.id]
        for node_id in node_ids:
            self.adjacency[node_id].remove(track_id)
            self.remove_node_if_unused(node_id)

    def remove_node_if_unused(self, node_id):
        if not self.adjacency[node_id]:
            del self.adjacency[node_id]
            del self.nodes[node_id]
