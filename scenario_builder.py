import math

import pygame as pg

import config
from network import RailwayNetwork


class ScenarioBuilder:
    def __init__(self, camera):
        self.camera = camera
        self.network = RailwayNetwork()
        self.selected_node = None
        self.font = pg.font.SysFont("consolas", 14)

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

    def handle_event(self, event):
        if event.type != pg.MOUSEBUTTONDOWN:
            return
        if event.button == 3:
            self.selected_node = None
            return
        if event.button != 1:
            return
        node = self.get_hovered_node(event.pos)
        target = self.get_target_position(event.pos)
        if self.selected_node is None:
            if node is None:
                node = self.network.add_node(target)
            self.selected_node = node
            return
        if node is self.selected_node:
            return
        distance = self.selected_node.position.distance_to(target)
        if distance < config.TRACK_MIN_LENGTH:
            return
        if node is None:
            node = self.network.add_node(target)
        track = self.network.add_track(self.selected_node.id, node.id)
        if track is not None:
            self.selected_node = node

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

    def draw_preview(self, screen):
        mouse_pos = pg.mouse.get_pos()
        target = self.get_target_position(mouse_pos)
        end = self.camera.world_to_screen(target)
        pg.draw.circle(
            screen, config.TRACK_PREVIEW_COLOR, end, config.NODE_RADIUS_PX + 2, 1
        )
        if self.selected_node is None:
            return
        start = self.camera.world_to_screen(self.selected_node.position)
        track_width = config.TRACK_GAUGE + 2 * config.RAIL_HEAD_WIDTH
        pg.draw.line(
            screen,
            config.TRACK_PREVIEW_COLOR,
            start,
            end,
            max(1, round(track_width * self.camera.zoom)),
        )
        distance = self.selected_node.position.distance_to(target)
        label = self.font.render(f"{distance:.2f} m", True, config.TRACK_PREVIEW_COLOR)
        midpoint = (start + end) / 2
        screen.blit(label, (midpoint.x + 8, midpoint.y - 20))

    def draw(self, screen):
        self.network.draw(screen, self.camera)
        self.draw_nodes(screen)
        self.draw_preview(screen)
