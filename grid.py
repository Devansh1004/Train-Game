import math

import pygame as pg

import config


class Grid:
    def __init__(self):
        self.spacing = config.GRID_SPACING
        self.min_screen_spacing = config.GRID_MIN_SCREEN_SPACING
        self.color = config.GRID_COLOR
        self.axis_color = config.GRID_AXIS_COLOR
        
    def get_spacing(self, camera):
        spacing = self.spacing
        while spacing * camera.zoom < self.min_screen_spacing:
            spacing *= 2
        return spacing
    
    def draw(self, screen, camera):
        width, height = screen.get_size()
        top_left = camera.screen_to_world((0, 0))
        bottom_right = camera.screen_to_world((width, height))
        spacing = self.get_spacing(camera)
        start_x = math.floor(top_left.x / spacing) * spacing
        end_x = math.ceil(bottom_right.x / spacing) * spacing
        start_y = math.floor(top_left.y / spacing) * spacing
        end_y = math.ceil(bottom_right.y / spacing) * spacing
        
        for x in range(start_x, end_x + spacing, spacing):
            start = camera.world_to_screen((x, top_left.y))
            end = camera.world_to_screen((x, bottom_right.y))
            color = self.axis_color if x == 0 else self.color
            pg.draw.line(screen,color,start,end,2 if x == 0 else 1)
        for y in range(start_y, end_y + spacing, spacing):
            start = camera.world_to_screen((top_left.x, y))
            end = camera.world_to_screen((bottom_right.x, y))
            color = self.axis_color if y == 0 else self.color
            pg.draw.line(screen, color, start, end, 2 if y == 0 else 1)