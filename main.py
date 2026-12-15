from enum import Enum, auto
from functools import lru_cache

import pygame as pg
import pygame_widgets as pgw
from pygame_widgets.button import Button
from pygame_widgets.widget import WidgetHandler

import config
from camera import Camera
from grid import Grid
from scenario_builder import ScenarioBuilder


class GameState(Enum):
    PLAYING = auto()
    MAIN_MENU = auto()
    SCENARIO_BUILDER = auto()
    SCENARIO_SELECTION = auto()
    EXIT = auto()


class Game:
    def __init__(self):
        pg.init()
        self.screen = pg.display.set_mode(size=config.WINDOW_SIZE, flags=pg.RESIZABLE)
        pg.display.set_caption("Railway Simulator")
        self.clock = pg.time.Clock()
        self.running = True
        self.state = GameState.MAIN_MENU
        self.buttons = []
        self.camera = Camera(self.screen.get_size())
        self.grid = Grid()
        self.scenario_builder = ScenarioBuilder(self.camera)
        self.debug_font = pg.font.SysFont("consolas", 15)
        self.create_main_menu()

    def create_main_menu(self):
        for button in self.buttons:
            WidgetHandler.removeWidget(button)
        self.buttons.clear()

        width = self.screen.get_width()
        height = self.screen.get_height()
        btn_w = max(1, int(width * config.MAINMENU_BUTTON_WIDTH_MULT))
        btn_h = max(1, int(height * config.MAINMENU_BUTTON_HEIGHT_MULT))
        gap = int(height * config.MAINMENU_BUTTON_GAP_MULT)
        radius = int(btn_h * config.MAINMENU_BUTTON_RADIUS_MULT)
        margin = int(min(btn_h, btn_w) * config.MAINMENU_BUTTON_MARGIN_MULT)
        shadow = int(btn_h * config.MAINMENU_BUTTON_SHADOW_MULT)

        total_height = 3 * btn_h + 2 * gap

        btn_x = (self.screen.get_width() - btn_w) // 2
        btn_y = (self.screen.get_height() - total_height) // 2

        button_data = [
            ("Play", "#69db7c", "#b2f2bb", "#40c057", GameState.SCENARIO_SELECTION),
            (
                "Scenario Builder",
                "#4dabf7",
                "#a5d8ff",
                "#228be6",
                GameState.SCENARIO_BUILDER,
            ),
            ("Exit", "#ff8787", "#ffc9c9", "#fa5252", GameState.EXIT),
        ]

        for i, data in enumerate(button_data):
            text, inactive, hover, pressed, state = data

            font_size = max(
                1,
                int(
                    btn_h
                    * config.MAINMENU_BUTTON_FONTSIZE_MULT
                    * (0.8 if i == 1 else 1)
                ),
            )
            font = pg.font.SysFont("calibri", font_size)

            while font.size(text)[0] > btn_w - 2 * margin:
                if font_size <= 1:
                    break

                font_size -= 1
                font = pg.font.SysFont("calibri", font_size)

            button = Button(
                self.screen,
                btn_x,
                btn_y + i * (btn_h + gap),
                btn_w,
                btn_h,
                text=text,
                font=font,
                margin=margin,
                radius=radius,
                inactiveColour=inactive,
                hoverColour=hover,
                pressedColour=pressed,
                shadowDistance=shadow,
                onClick=lambda s=state: self.change_state(s),
            )

            if self.state != GameState.MAIN_MENU:
                button.hide()

            self.buttons.append(button)

    def change_state(self, state):
        self.state = state
        self.camera.dragging = False

        for button in self.buttons:
            button.hide()

        if state == GameState.MAIN_MENU:
            for button in self.buttons:
                button.show()

        elif state == GameState.EXIT:
            self.running = False

    def run(self):
        while self.running:
            dt = self.clock.tick(config.FPS) / 1000
            events = pg.event.get()

            self.handle_events(events)
            self.update(dt)
            self.render()

            pgw.update(events)
            pg.display.update()

        pg.quit()

    def handle_events(self, events):
        for event in events:
            if event.type == pg.QUIT:
                self.running = False
                continue

            elif event.type == pg.KEYDOWN:
                if event.key == pg.K_ESCAPE:
                    building = (
                        self.state == GameState.SCENARIO_BUILDER
                        and self.scenario_builder.selected_node is not None
                    )
                    self.scenario_builder.cancel_operation()
                    if not building:
                        self.change_state(GameState.MAIN_MENU)
                    continue

            elif event.type == pg.VIDEORESIZE:
                self.screen = pg.display.get_surface()
                self.create_main_menu()
                self.camera.resize(self.screen.get_size())

            if self.state in (GameState.SCENARIO_BUILDER, GameState.PLAYING):
                self.camera.handle_event(event)
            if self.state == GameState.SCENARIO_BUILDER:
                self.scenario_builder.handle_event(event)

    def update(self, dt):
        if self.state == GameState.PLAYING:
            # TODO
            pass

    def render(self):
        self.screen.fill(config.WORLD_BACKGROUND_COLOR)
        if self.state == GameState.MAIN_MENU:
            pass
        elif self.state == GameState.SCENARIO_SELECTION:
            self.render_text("Scenario Selection")
        elif self.state == GameState.SCENARIO_BUILDER:
            self.screen.fill(config.WORLD_BACKGROUND_COLOR)
            self.grid.draw(self.screen, self.camera)
            self.scenario_builder.draw(self.screen)
            self.draw_debug_info()

        elif self.state == GameState.PLAYING:
            self.screen.fill(config.WORLD_BACKGROUND_COLOR)
            self.grid.draw(self.screen, self.camera)

    def draw_debug_info(self):
        mouse_screen = pg.mouse.get_pos()
        mouse_world = self.camera.screen_to_world(mouse_screen)
        camera_pos = self.camera.position
        grid_spacing = self.grid.get_spacing(self.camera)
        info = [
            f"FPS: {self.clock.get_fps():.1f}",
            f"Zoom: {self.camera.zoom:.3f} px/m",
            f"Camera X: {camera_pos.x:.2f} m",
            f"Camera Y: {camera_pos.y:.2f} m",
            f"Mouse X: {mouse_world.x:.2f} m",
            f"Mouse Y: {mouse_world.y:.2f} m",
            f"Grid: {grid_spacing} m",
            "",
            "LMB: Draw Tracks",
            "RMB: Pan",
            "Scroll: Zoom",
            "Home: Reset Camera",
            "Esc: Cancel/Main Menu",
            f"G: Change Snap ({self.scenario_builder.snap_spacing:g} m)",
            "Hold Ctrl: Draw parallel track",
        ]

        y = 10

        for line in info:
            surface = self.debug_font.render(line, True, "#343a40")

            self.screen.blit(surface, (10, y))

            y += 20

    @staticmethod
    @lru_cache(maxsize=1)
    def fit_font(text, width, height):
        font_size = max(1, int(height * 0.055))

        font = pg.font.SysFont("Arial", font_size)

        while font.size(text)[0] > width * 0.9:
            if font_size <= 1:
                break

            font_size -= 1
            font = pg.font.SysFont("Arial", font_size)

        return font

    def render_text(self, text):
        font = self.fit_font(text, *self.screen.get_size())
        surface = font.render(text, True, "#343a40")
        rect = surface.get_rect(center=self.screen.get_rect().center)
        self.screen.blit(surface, rect)


if __name__ == "__main__":
    Game().run()
