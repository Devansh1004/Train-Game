import math

import pygame as pg

import config
from editor_mode import EditorMode
from geometry import BezierCurve, smooth_controls
from network import RailwayNetwork
from signals import Signal, draw_signal
from track import Node, draw_geometry


class ScenarioBuilder:
    def __init__(self, camera):
        self.camera = camera
        self.network = RailwayNetwork()
        self.selected_node = None
        self.snap_spacing = config.GRID_SNAP_OPTIONS[0]
        self.font = pg.font.SysFont("consolas", 14)

        self.mode = EditorMode.STRAIGHT
        self.selected_track = None
        self.selected_signal = None
        self.pending_control_points = []
        self.end_point_mode = False
        self.start_direction = None
        self.dragged_control_point = None
        self.dragged_node = None
        self.drag_limits = {}
        self.drag_enforce = []
        self.drag_origin = None
        self.merge_target = None
        self.preview_key = None
        self.preview_geometry = None

    @property
    def end_point_active(self):
        return self.mode == EditorMode.BEZIER and self.end_point_mode

    def cancel_operation(self):
        if self.selected_node is not None and self.selected_node.id is not None:
            self.network.remove_node_if_unused(self.selected_node.id)
        self.selected_node = None
        self.selected_track = None
        self.selected_signal = None
        self.pending_control_points.clear()
        self.start_direction = None
        self.dragged_control_point = None
        if self.dragged_node is not None:
            self.network.move_node(self.dragged_node, self.drag_origin)
        self.dragged_node = None
        self.merge_target = None
        self.preview_key = None
        self.preview_geometry = None

    def change_mode(self, mode):
        self.cancel_operation()
        self.mode = mode

    def snap_position(self, position):
        if pg.key.get_mods() & pg.KMOD_SHIFT:
            return position
        spacing = self.snap_spacing
        return pg.Vector2(
            math.floor(position.x / spacing + 0.5) * spacing,
            math.floor(position.y / spacing + 0.5) * spacing,
        )

    def get_hovered_node(self, screen_pos):
        return self.network.find_node_at(
            screen_pos, self.camera, config.NODE_HIT_RADIUS_PX
        )

    def get_target_position(self, screen_pos):
        hovered_node = self.get_hovered_node(screen_pos)
        if hovered_node is not None:
            return hovered_node.position.copy()
        hit = self.network.find_track_point(
            screen_pos, self.camera, config.TRACK_HIT_RADIUS_PX
        )
        if hit is not None:
            track, t = hit
            return track.geometry.point_at(t)
        world_pos = self.camera.screen_to_world(screen_pos)
        return self.snap_position(world_pos)

    def find_node_at_position(self, position):
        for node in self.network.nodes.values():
            if node.position.distance_to(position) < 1e-6:
                return node
        return None

    def find_track_point_at_position(self, position):
        hit = self.network.find_track_point(
            self.camera.world_to_screen(position),
            self.camera,
            config.TRACK_HIT_RADIUS_PX,
        )
        if hit is None:
            return None
        track, t = hit
        if track.geometry.point_at(t).distance_to(position) > 0.01:
            return None
        return hit

    def get_or_create_node(self, position):
        node = self.find_node_at_position(position)
        if node is not None:
            return node
        hit = self.find_track_point_at_position(position)
        if hit is None:
            return self.network.add_node(position)
        track, t = hit
        node = self.network.split_track(track.id, t)
        if node is not None:
            return node
        return min(
            (track.start_node, track.end_node),
            key=lambda end: end.position.distance_to(position),
        )

    def leaving_directions(self, position):
        node = self.find_node_at_position(position)
        if node is None:
            hit = self.find_track_point_at_position(position)
            if hit is None:
                return []
            track, t = hit
            direction = track.geometry.tangent_at(t)
            return [direction, -direction]
        return [
            self.network.leaving_direction(track, node)
            for track in self.network.get_connected_tracks(node.id)
        ]

    def smooth_from_start(self, position):
        start = self.selected_node.position
        directions = self.leaving_directions(start)
        if not directions:
            return position
        offset = position - start
        direction = max(directions, key=offset.dot)
        return start + direction * max(0.0, offset.dot(direction))

    def fit_controls(self, target):
        controls = list(self.pending_control_points)
        if not controls:
            return controls
        start = self.selected_node.position
        last = controls[-1]
        start_locked = len(controls) == 1 and self.leaving_directions(start)
        candidates = []
        for direction in self.leaving_directions(target):
            if start_locked:
                ray = controls[0] - start
                cross = ray.cross(direction)
                if abs(cross) < 1e-9:
                    continue
                offset = target - start
                along_ray = offset.cross(direction) / cross
                along_end = offset.cross(ray) / cross
                if along_ray > 0 and along_end > 0:
                    candidates.append(start + ray * along_ray)
            else:
                along_end = (last - target).dot(direction)
                if along_end > 0:
                    candidates.append(target + direction * along_end)
        if candidates:
            controls[-1] = min(candidates, key=last.distance_to)
        return controls

    def overlaps_straight_track(self, points):
        geometry = self.get_preview_geometry(points)
        for t in (0.25, 0.5, 0.75):
            hit = self.find_track_point_at_position(geometry.point_at(t))
            if hit is None or hit[0].control_points:
                return False
        return True

    def is_allowed(self, controls, target):
        points = [self.selected_node.position, *controls, target]
        if self.get_preview_geometry(points).min_radius < config.TRACK_MIN_RADIUS:
            return False
        if self.overlaps_straight_track(points):
            return False
        directions = self.leaving_directions(target)
        if not directions:
            return True
        arrival = points[-2] - target
        if arrival.length_squared() == 0:
            return False
        arrival = arrival.normalize()
        return any(arrival.dot(direction) > 1 - 1e-6 for direction in directions)

    def lock_parallel(self, target, screen_pos):
        if self.mode != EditorMode.STRAIGHT or not pg.key.get_mods() & pg.KMOD_CTRL:
            return target
        start = self.selected_node.position
        if self.leaving_directions(start):
            return target
        hit = self.network.find_track_point(
            screen_pos, self.camera, config.PARALLEL_SEARCH_RADIUS_PX
        )
        if hit is None:
            return target
        track, t = hit
        direction = track.geometry.tangent_at(t)
        return start + direction * (target - start).dot(direction)

    def start_directions(self):
        directions = self.leaving_directions(self.selected_node.position)
        if directions or self.start_direction is None:
            return directions
        return [self.start_direction]

    def end_point_controls(self, target):
        return smooth_controls(
            self.selected_node.position,
            target,
            self.start_directions(),
            self.leaving_directions(target),
            config.TRACK_MIN_RADIUS,
        )

    def plan_controls(self, target):
        if self.end_point_active:
            return self.end_point_controls(target)
        return self.fit_controls(target)

    def select_start(self, screen_pos):
        position = self.get_target_position(screen_pos)
        if (
            self.find_node_at_position(position) is None
            and self.find_track_point_at_position(position) is not None
        ):
            self.selected_node = Node(None, position)
            return
        self.selected_node = self.get_or_create_node(position)

    def handle_straight_click(self, screen_pos):
        if self.selected_node is None:
            self.select_start(screen_pos)
            return
        self.finish_track(screen_pos)

    def handle_bezier_click(self, screen_pos):
        if self.selected_node is None:
            self.select_start(screen_pos)
            return
        position = self.snap_position(self.camera.screen_to_world(screen_pos))
        if not self.pending_control_points:
            position = self.smooth_from_start(position)
            start = self.selected_node.position
            if position.distance_to(start) < config.TRACK_MIN_LENGTH:
                return
        self.pending_control_points.append(position)

    def handle_end_point_click(self, screen_pos):
        if self.selected_node is None:
            self.select_start(screen_pos)
            return
        if not self.start_directions():
            offset = self.get_target_position(screen_pos) - self.selected_node.position
            if offset.length() >= config.TRACK_MIN_LENGTH:
                self.start_direction = offset.normalize()
            return
        self.finish_track(screen_pos)

    def finish_track(self, screen_pos):
        if self.selected_node is None:
            return
        target = self.get_target_position(screen_pos)
        if not self.pending_control_points and not self.end_point_active:
            target = self.smooth_from_start(target)
        target = self.lock_parallel(target, screen_pos)
        if target.distance_to(self.selected_node.position) < config.TRACK_MIN_LENGTH:
            return
        controls = self.plan_controls(target)
        if controls is None or not self.is_allowed(controls, target):
            return
        if self.selected_node.id is None:
            self.selected_node = self.get_or_create_node(self.selected_node.position)
        end_node = self.get_or_create_node(target)
        if end_node is self.selected_node:
            return
        track = self.network.add_track(
            self.selected_node.id,
            end_node.id,
            control_points=controls,
        )
        if track is not None:
            self.selected_node = end_node
            self.pending_control_points.clear()
            self.start_direction = None

    def find_control_point(self, screen_pos):
        if self.selected_track is None:
            return None
        screen_pos = pg.Vector2(screen_pos)
        for i, point in enumerate(self.selected_track.control_points):
            position = self.camera.world_to_screen(point)
            if position.distance_to(screen_pos) <= (config.CONTROL_POINT_HIT_RADIUS_PX):
                return i
        return None

    def handle_selection_click(self, screen_pos):
        index = self.find_control_point(screen_pos)
        if index is not None:
            self.dragged_control_point = index
            return
        arrow = self.find_switch_arrow(screen_pos)
        if arrow is not None:
            self.network.cycle_switch(*arrow)
            return
        node = self.get_hovered_node(screen_pos)
        if node is not None:
            self.begin_node_drag(node)
            return
        signal = self.network.find_signal_at(
            screen_pos, self.camera, config.SIGNAL_HIT_RADIUS_PX
        )
        if signal is not None:
            signal.stop = not signal.stop
            self.selected_signal = signal
            self.selected_track = None
            return
        self.selected_signal = None
        self.selected_track = self.network.find_track_at(
            screen_pos, self.camera, config.TRACK_HIT_RADIUS_PX
        )

    def signal_placement(self, screen_pos):
        hit = self.network.find_track_point(
            screen_pos, self.camera, config.SIGNAL_PLACE_RADIUS_PX
        )
        if hit is None:
            return None
        track, t = hit
        point = track.geometry.point_at(t)
        forward = track.geometry.tangent_at(t)
        left = pg.Vector2(forward.y, -forward.x)
        cursor = self.camera.screen_to_world(screen_pos)
        direction = 1 if (cursor - point).dot(left) >= 0 else -1
        step = self.snap_spacing
        distance = round(track.geometry.distance_at(t) / step) * step
        distance = min(
            max(distance, config.TRACK_MIN_LENGTH),
            track.length - config.TRACK_MIN_LENGTH,
        )
        for other in self.network.signals_on(track.id):
            if other.direction == direction and abs(other.distance - distance) < 3:
                return None
        return track, distance, direction

    def handle_signal_click(self, screen_pos):
        placement = self.signal_placement(screen_pos)
        if placement is not None:
            track, distance, direction = placement
            self.network.add_signal(track.id, distance, direction)

    def begin_node_drag(self, node):
        tracks = self.network.get_connected_tracks(node.id)
        self.dragged_node = node
        self.drag_origin = node.position.copy()
        self.merge_target = None
        self.drag_limits = {
            track.id: min(config.TRACK_MIN_RADIUS, track.geometry.min_radius)
            for track in tracks
        }
        affected = {node.id}
        for track in tracks:
            affected |= {track.start_node.id, track.end_node.id}
        self.drag_enforce = [i for i in affected if self.network.node_is_smooth(i)]

    def find_merge_target(self, screen_pos):
        node = self.dragged_node
        other = self.network.find_node_at(
            screen_pos, self.camera, config.NODE_HIT_RADIUS_PX, exclude=node
        )
        if other is None:
            return None
        old = node.position.copy()
        self.network.move_node(node, other.position)
        if self.network.merge_is_valid(
            node, other, self.drag_limits, self.drag_enforce
        ):
            return other
        self.network.move_node(node, old)
        return None

    def finish_node_drag(self):
        node, other = self.dragged_node, self.merge_target
        self.dragged_node = None
        self.merge_target = None
        if node is None or other is None:
            return
        track = self.selected_track
        if (
            track is not None
            and track.start_node in (node, other)
            and track.end_node in (node, other)
        ):
            self.selected_track = None
        self.network.merge_nodes(node, other)

    def drag_node(self, screen_pos):
        node = self.dragged_node
        self.merge_target = self.find_merge_target(screen_pos)
        if self.merge_target is not None:
            return
        target = self.snap_position(self.camera.screen_to_world(screen_pos))
        target = self.network.project_node_position(node, target)
        old = node.position.copy()

        def fits(position):
            self.network.move_node(node, position)
            if any(
                other is not node
                and other.position.distance_to(position) < config.TRACK_MIN_LENGTH
                for other in self.network.nodes.values()
            ):
                return False
            return self.network.move_is_valid(node, self.drag_limits, self.drag_enforce)

        if fits(target):
            return
        low, high = 0.0, 1.0
        for _ in range(12):
            middle = (low + high) / 2
            if fits(old.lerp(target, middle)):
                low = middle
            else:
                high = middle
        self.network.move_node(node, old.lerp(target, low))

    def lock_control_point(self, position):
        track = self.selected_track
        points = track.control_points
        index = self.dragged_control_point
        nodes = []
        if index == 0:
            nodes.append(track.start_node)
        if index == len(points) - 1:
            nodes.append(track.end_node)
        nodes = [
            node
            for node in nodes
            if len(self.network.adjacency[node.id]) > 1
            and points[index] != node.position
        ]
        if not nodes:
            return position
        direction = (points[index] - nodes[0].position).normalize()
        along = (position - nodes[0].position).dot(direction)
        if along < config.TRACK_MIN_LENGTH:
            return None
        locked = nodes[0].position + direction * along
        for node in nodes[1:]:
            before = (points[index] - node.position).normalize()
            after = locked - node.position
            if after.length_squared() == 0 or after.normalize().dot(before) < 1 - 1e-9:
                return None
        return locked

    def limit_control_point(self, position):
        track = self.selected_track
        index = self.dragged_control_point
        old = track.control_points[index]
        limit = min(config.TRACK_MIN_RADIUS, track.geometry.min_radius)

        def fits(candidate):
            controls = list(track.control_points)
            controls[index] = candidate
            points = [track.start_node.position, *controls, track.end_node.position]
            return BezierCurve(points).min_radius >= limit

        if fits(position):
            return position
        low, high = 0.0, 1.0
        for _ in range(12):
            middle = (low + high) / 2
            if fits(old.lerp(position, middle)):
                low = middle
            else:
                high = middle
        return old.lerp(position, low)

    def move_control_point(self, screen_pos):
        if self.selected_track is None:
            return
        if self.dragged_control_point is None:
            return
        position = self.snap_position(self.camera.screen_to_world(screen_pos))
        position = self.lock_control_point(position)
        if position is None:
            return
        position = self.limit_control_point(position)
        self.selected_track.control_points[self.dragged_control_point] = position
        self.selected_track.rebuild_geometry()

    def handle_keydown(self, event):
        if event.key == pg.K_1:
            self.change_mode(EditorMode.STRAIGHT)
        elif event.key == pg.K_2:
            if self.mode == EditorMode.BEZIER:
                self.cancel_operation()
                self.end_point_mode = not self.end_point_mode
            else:
                self.change_mode(EditorMode.BEZIER)
        elif event.key == pg.K_v:
            self.change_mode(EditorMode.SELECT)
        elif event.key == pg.K_s:
            self.change_mode(EditorMode.SIGNAL)
        elif event.key == pg.K_g:
            options = config.GRID_SNAP_OPTIONS
            self.snap_spacing = options[
                (options.index(self.snap_spacing) + 1) % len(options)
            ]
        elif event.key == pg.K_RETURN:
            if self.mode == EditorMode.BEZIER and not self.end_point_mode:
                self.finish_track(pg.mouse.get_pos())
        elif event.key == pg.K_BACKSPACE:
            if self.pending_control_points:
                self.pending_control_points.pop()
            elif self.start_direction is not None:
                self.start_direction = None
            elif self.selected_node is not None:
                self.cancel_operation()
        elif event.key == pg.K_DELETE and self.mode == EditorMode.SELECT:
            if self.selected_signal is not None:
                del self.network.signals[self.selected_signal.id]
                self.selected_signal = None
            elif self.selected_track is not None:
                self.network.remove_track(self.selected_track.id)
                self.selected_track = None
                self.dragged_control_point = None

    def handle_event(self, event):
        if event.type == pg.KEYDOWN:
            self.handle_keydown(event)
        elif event.type == pg.MOUSEBUTTONDOWN:
            if event.button != 1:
                return
            if self.mode == EditorMode.STRAIGHT:
                self.handle_straight_click(event.pos)
            elif self.mode == EditorMode.BEZIER and self.end_point_mode:
                self.handle_end_point_click(event.pos)
            elif self.mode == EditorMode.BEZIER:
                self.handle_bezier_click(event.pos)
            elif self.mode == EditorMode.SELECT:
                self.handle_selection_click(event.pos)
            elif self.mode == EditorMode.SIGNAL:
                self.handle_signal_click(event.pos)
        elif event.type == pg.MOUSEMOTION:
            if self.mode == EditorMode.SELECT:
                self.move_control_point(event.pos)
                if self.dragged_node is not None:
                    self.drag_node(event.pos)
        elif event.type == pg.MOUSEBUTTONUP:
            if event.button == 1:
                self.dragged_control_point = None
                self.finish_node_drag()
        elif event.type == pg.WINDOWFOCUSLOST:
            self.dragged_control_point = None
            self.finish_node_drag()

    def get_preview_geometry(self, points):
        key = tuple((float(p[0]), float(p[1])) for p in points)
        if key != self.preview_key:
            self.preview_geometry = BezierCurve(points)
            self.preview_key = key
        return self.preview_geometry

    def draw_control_polygon(self, screen, points):
        screen_points = [self.camera.world_to_screen(p) for p in points]
        if len(screen_points) >= 2:
            pg.draw.lines(screen, config.CONTROL_POLYGON_COLOR, False, screen_points, 1)
        for position in screen_points[1:-1]:
            pg.draw.circle(
                screen,
                config.CONTROL_POINT_COLOR,
                position,
                config.CONTROL_POINT_RADIUS_PX,
            )

    def draw_switch_path(self, screen, node, track):
        length = track.length
        reach = min(config.SWITCH_PATH_LENGTH, length)
        points = []
        for i in range(25):
            distance = reach * i / 24
            if track.start_node is not node:
                distance = length - distance
            point = track.geometry.point_at_distance(distance)
            points.append(self.camera.world_to_screen(point))
        width = max(2, round(0.6 * self.camera.zoom))
        pg.draw.lines(screen, config.SWITCH_PATH_COLOR, False, points, width)

    def find_switch_arrow(self, screen_pos):
        point = pg.Vector2(screen_pos)
        length = config.SWITCH_ARROW_LENGTH_PX
        for node in self.network.nodes.values():
            base = self.camera.world_to_screen(node.position)
            for group in self.network.switch_groups(node):
                track = self.network.selected_out_track(node, group)
                direction = -self.network.leaving_direction(track, node)
                along = (point - base).dot(direction)
                if not 10 <= along <= length:
                    continue
                if abs((point - base).cross(direction)) <= 8:
                    return node, group
        return None

    def draw_switch_arrow(self, screen, node, track):
        direction = -self.network.leaving_direction(track, node)
        if direction.length_squared() == 0:
            return
        side = pg.Vector2(-direction.y, direction.x)
        base = self.camera.world_to_screen(node.position)
        length = config.SWITCH_ARROW_LENGTH_PX
        neck = base + direction * (length - 14)
        outline = [
            base + direction * 6 + side * 3,
            neck + side * 3,
            neck + side * 8,
            base + direction * length,
            neck - side * 8,
            neck - side * 3,
            base + direction * 6 - side * 3,
        ]
        pg.draw.polygon(screen, config.SWITCH_ARROW_COLOR, outline)
        pg.draw.aalines(screen, config.SWITCH_ARROW_COLOR, True, outline)

    def draw_switches(self, screen):
        for node in self.network.nodes.values():
            for group in self.network.switch_groups(node):
                track = self.network.selected_out_track(node, group)
                self.draw_switch_path(screen, node, track)
                self.draw_switch_arrow(screen, node, track)

    def draw_signals(self, screen):
        for signal in self.network.signals.values():
            track = self.network.tracks[signal.track_id]
            aspect = self.network.signal_aspect(signal)
            selected = signal is self.selected_signal
            draw_signal(screen, self.camera, track, signal, aspect, selected)

    def draw_signal_preview(self, screen):
        placement = self.signal_placement(pg.mouse.get_pos())
        if placement is None:
            return
        track, distance, direction = placement
        ghost = Signal(0, track.id, distance, direction)
        draw_signal(screen, self.camera, track, ghost, "green", alpha=140)

    def draw_nodes(self, screen):
        hovered_node = self.get_hovered_node(pg.mouse.get_pos())
        nodes = list(self.network.nodes.values())
        if self.selected_node is not None and self.selected_node.id is None:
            nodes.append(self.selected_node)
        for node in nodes:
            color = config.NODE_COLOR
            if node is self.selected_node:
                color = config.NODE_SELECTED_COLOR
            elif node is hovered_node:
                color = config.NODE_HOVER_COLOR
            position = self.camera.world_to_screen(node.position)
            pg.draw.circle(screen, color, position, config.NODE_RADIUS_PX)

    def draw_length_label(self, screen, geometry):
        midpoint = geometry.point_at_distance(geometry.length / 2)
        position = self.camera.world_to_screen(midpoint)
        label = self.font.render(
            f"{geometry.length:.2f} m", True, config.TRACK_PREVIEW_COLOR
        )
        screen.blit(label, (position.x + 8, position.y - 20))

    def draw_preview(self, screen):
        if self.mode == EditorMode.SELECT:
            return
        target = self.get_target_position(pg.mouse.get_pos())
        if self.selected_node is not None and not self.end_point_active:
            if not self.pending_control_points:
                target = self.smooth_from_start(target)
            target = self.lock_parallel(target, pg.mouse.get_pos())
        target_screen = self.camera.world_to_screen(target)
        pg.draw.circle(
            screen,
            config.TRACK_PREVIEW_COLOR,
            target_screen,
            config.NODE_RADIUS_PX + 2,
            1,
        )
        if self.selected_node is None:
            return
        if self.end_point_active and not self.start_directions():
            controls, allowed = [], True
        else:
            controls = self.plan_controls(target)
            allowed = controls is not None and self.is_allowed(controls, target)
            controls = controls or []
        points = [self.selected_node.position, *controls, target]
        geometry = self.get_preview_geometry(points)
        if self.mode == EditorMode.BEZIER and not self.end_point_mode:
            self.draw_control_polygon(screen, points)
        if allowed:
            draw_geometry(screen, self.camera, geometry, config.TRACK_PREVIEW_COLOR)
        else:
            overlay = pg.Surface(screen.get_size(), pg.SRCALPHA)
            overlay.fill((*pg.Color(config.TRACK_INVALID_COLOR)[:3], 0))
            draw_geometry(overlay, self.camera, geometry, config.TRACK_INVALID_COLOR)
            screen.blit(overlay, (0, 0))
        self.draw_length_label(screen, geometry)

    def draw_selection(self, screen):
        if self.selected_track is None:
            return
        track = self.selected_track
        track.draw(screen, self.camera, config.TRACK_SELECTED_COLOR)
        points = [
            track.start_node.position,
            *track.control_points,
            track.end_node.position,
        ]
        self.draw_control_polygon(screen, points)
        self.draw_length_label(screen, track.geometry)

    def draw_editor_info(self, screen):
        title = f"Tool: {self.mode.name}"
        if self.mode == EditorMode.BEZIER:
            title = "Curved Track : " + (
                "End Point Mode" if self.end_point_mode else "Bezier Mode"
            )
        lines = [
            title,
            f"Nodes: {len(self.network.nodes)}",
            f"Tracks: {len(self.network.tracks)}",
            "",
            "1: Straight",
            "2: Bezier",
            "V: Select",
            "S: Add Signal",
        ]
        if self.mode == EditorMode.BEZIER and not self.end_point_mode:
            lines.extend(
                [
                    "",
                    f"Control points: {len(self.pending_control_points)}",
                    "Enter: Finish curve",
                    "Backspace: Undo point",
                ]
            )
        if self.selected_track is not None:
            lines.extend(
                [
                    "",
                    f"Track: {self.selected_track.id}",
                    f"Length: {self.selected_track.length:.2f} m",
                    f"Degree: {len(self.selected_track.control_points) + 1}",
                    "Delete: Remove track",
                ]
            )

        y = 12

        for line in lines:
            surface = self.font.render(line, True, config.EDITOR_TEXT_COLOR)
            x = max(5, screen.get_width() - surface.get_width() - 15)
            screen.blit(surface, (x, y))
            y += 18

    def draw(self, screen):
        self.network.draw(screen, self.camera)
        if self.mode == EditorMode.SELECT:
            self.draw_selection(screen)
        elif self.mode == EditorMode.SIGNAL:
            self.draw_signal_preview(screen)
        else:
            self.draw_preview(screen)
        self.draw_switches(screen)
        self.draw_signals(screen)
        self.draw_nodes(screen)
        self.draw_editor_info(screen)
