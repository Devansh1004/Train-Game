import pygame as pg

import config


class Camera:
    def __init__(self, viewport_size):
        self.position = pg.Vector2(config.CAMERA_INITIAL_POSITION)
        self.viewport_size = pg.Vector2(viewport_size)
        self.zoom = config.CAMERA_INITIAL_ZOOM
        self.min_zoom = config.CAMERA_MIN_ZOOM
        self.max_zoom = config.CAMERA_MAX_ZOOM
        self.zoom_factor = config.CAMERA_ZOOM_FACTOR
        self.dragging = False
        
    @property
    def viewport_center(self):
        return self.viewport_size / 2
    
    def world_to_screen(self, world_pos):
        world_pos = pg.Vector2(world_pos)
        return ((world_pos - self.position) * self.zoom + self.viewport_center)
    
    def screen_to_world(self, screen_pos):
        screen_pos = pg.Vector2(screen_pos)
        return ((screen_pos - self.viewport_center) / self.zoom + self.position)
    
    def resize(self, viewport_size):
        self.viewport_size = pg.Vector2(viewport_size)
        
    def pan(self, delta):
        self.position -= pg.Vector2(delta) / self.zoom
        
    def zoom_at(self, screen_pos, scroll_amount):
        world_before = self.screen_to_world(screen_pos)
        new_zoom = self.zoom * (self.zoom_factor ** scroll_amount)
        self.zoom = max(self.min_zoom, min(self.max_zoom, new_zoom))
        world_after = self.screen_to_world(screen_pos)
        self.position += world_before - world_after
        
    def reset(self):
        self.position = pg.Vector2(config.CAMERA_INITIAL_POSITION)
        self.zoom = config.CAMERA_INITIAL_ZOOM
        self.dragging = False
        
    def handle_event(self, event):
        if event.type == pg.MOUSEBUTTONDOWN:
            if event.button == 1:
                self.dragging = True
        elif event.type == pg.MOUSEBUTTONUP:
            if event.button == 1:
                self.dragging = False
        elif event.type == pg.MOUSEMOTION:
            if self.dragging:
                self.pan(event.rel)
        elif event.type == pg.MOUSEWHEEL:
            self.zoom_at(pg.mouse.get_pos(), event.y)
        elif event.type == pg.WINDOWFOCUSLOST:
            self.dragging = False
        elif event.type == pg.KEYDOWN and event.key == pg.K_KP_0:
                self.reset()