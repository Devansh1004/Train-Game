import math

import pygame as pg

import config
from editor_mode import EditorMode
from geometry import BezierCurve
from network import RailwayNetwork


class ScenarioBuilder:
    def __init__(self, camera):
        self.camera = camera
        self.network = RailwayNetwork()
        self.selected_node = None
        self.font = pg.font.SysFont("consolas", 14)

        self.mode = EditorMode.STRAIGHT
        self.selected_track = None
        self.pending_control_points = []
        self.dragged_control_point = None
        self.preview_key = None
        self.preview_geometry = None

    def cancel_operation(self):
        self.selected_node = None
        self.selected_track = None
        self.pending_control_points.clear()
        self.dragged_control_point = None
        self.preview_key = None
        self.preview_geometry = None

    def change_mode(self, mode):
        self.cancel_operation()
        self.mode = mode

    @staticmethod
    def snap_position(position):
        if pg.key.get_mods() & pg.KMOD_SHIFT:
            return position
        spacing = config.GRID_SNAP_SPACING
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
        world_pos = self.camera.screen_to_world(screen_pos)
        return self.snap_position(world_pos)

    def get_or_create_node(self, screen_pos):
        node = self.get_hovered_node(screen_pos)
        if node is not None:
            return node
        position = self.get_target_position(screen_pos)
        for node in self.network.nodes.values():
            if node.position.distance_to(position) < 1e-6:
                return node
        return self.network.add_node(position)

    def handle_straight_click(self, screen_pos):
        if self.selected_node is None:
            self.selected_node = self.get_or_create_node(screen_pos)
            return
        self.finish_track(screen_pos)

    def handle_bezier_click(self, screen_pos):
        if self.selected_node is None:
            self.selected_node = self.get_or_create_node(screen_pos)
            return
        position = self.snap_position(self.camera.screen_to_world(screen_pos))
        self.pending_control_points.append(position)

    def finish_track(self, screen_pos):
        if self.selected_node is None:
            return
        target = self.get_target_position(screen_pos)
        if target.distance_to(self.selected_node.position) < config.TRACK_MIN_LENGTH:
            return
        end_node = self.get_or_create_node(screen_pos)
        if end_node is self.selected_node:
            return
        track = self.network.add_track(
            self.selected_node.id,
            end_node.id,
            control_points=self.pending_control_points,
        )
        if track is not None:
            self.selected_node = end_node
            self.pending_control_points.clear()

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
        self.selected_track = self.network.find_track_at(
            screen_pos, self.camera, config.TRACK_HIT_RADIUS_PX
        )

    def move_control_point(self, screen_pos):
        if self.selected_track is None:
            return
        if self.dragged_control_point is None:
            return
        position = self.snap_position(self.camera.screen_to_world(screen_pos))
        self.selected_track.control_points[self.dragged_control_point] = position
        self.selected_track.rebuild_geometry()

    def handle_keydown(self, event):
        if event.key == pg.K_1:
            self.change_mode(EditorMode.STRAIGHT)
        elif event.key == pg.K_2:
            self.change_mode(EditorMode.BEZIER)
        elif event.key == pg.K_3:
            self.change_mode(EditorMode.SELECT)
        elif event.key == pg.K_RETURN:
            if self.mode == EditorMode.BEZIER:
                self.finish_track(pg.mouse.get_pos())
        elif event.key == pg.K_BACKSPACE:
            if self.mode == EditorMode.BEZIER and self.pending_control_points:
                self.pending_control_points.pop()
        elif (
            event.key == pg.K_DELETE
            and self.mode == EditorMode.SELECT
            and self.selected_track is not None
        ):
            self.network.remove_track(self.selected_track.id)
            self.selected_track = None
            self.dragged_control_point = None

    def handle_event(self, event):
        if event.type == pg.KEYDOWN:
            self.handle_keydown(event)
        elif event.type == pg.MOUSEBUTTONDOWN:
            if event.button == 3:
                self.cancel_operation()
                return
            if event.button != 1:
                return
            if self.mode == EditorMode.STRAIGHT:
                self.handle_straight_click(event.pos)
            elif self.mode == EditorMode.BEZIER:
                self.handle_bezier_click(event.pos)
            elif self.mode == EditorMode.SELECT:
                self.handle_selection_click(event.pos)
        elif event.type == pg.MOUSEMOTION:
            if self.mode == EditorMode.SELECT:
                self.move_control_point(event.pos)
        elif event.type == pg.MOUSEBUTTONUP:
            if event.button == 1:
                self.dragged_control_point = None
        elif event.type == pg.WINDOWFOCUSLOST:
            self.dragged_control_point = None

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

    def draw_geometry(self, screen, geometry, color):
        screen_points = [
            self.camera.world_to_screen(p) for p in geometry.sample_points()
        ]
        if len(screen_points) < 2:
            return
        physical_width = config.TRACK_GAUGE + 2 * config.RAIL_HEAD_WIDTH
        width = max(1, round(physical_width * self.camera.zoom))
        pg.draw.lines(screen, color, False, screen_points, width)

    def draw_nodes(self, screen):
        hovered_node = self.get_hovered_node(pg.mouse.get_pos())
        for node in self.network.nodes.values():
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
        points = [self.selected_node.position, *self.pending_control_points, target]
        geometry = self.get_preview_geometry(points)
        if self.mode == EditorMode.BEZIER:
            self.draw_control_polygon(screen, points)
        self.draw_geometry(screen, geometry, config.TRACK_PREVIEW_COLOR)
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
        lines = [
            f"Tool: {self.mode.name}",
            f"Nodes: {len(self.network.nodes)}",
            f"Tracks: {len(self.network.tracks)}",
            "",
            "1: Straight",
            "2: Bezier",
            "3: Select",
        ]
        if self.mode == EditorMode.BEZIER:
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
        else:
            self.draw_preview(screen)
        self.draw_nodes(screen)
        self.draw_editor_info(screen)
