import pygame as pg
from config import FPS, WINDOW_SIZE, MAINMENU_BUTTON_HEIGHT, MAINMENU_BUTTON_WIDTH, MAINMENU_BUTTON_COLOR, MAINMENU_BUTTON_HOVER_COLOR
from enum import Enum, auto
class GameState(Enum):
    PLAYING = auto()
    MAIN_MENU = auto()
    SCENARIO_BUILDER = auto()
    SCENARIO_SELECTION = auto()
    EXIT = auto()
    
class Game:
    def __init__(self):
        pg.init()
        self.screen = pg.display.set_mode(size = WINDOW_SIZE, flags = pg.RESIZABLE)
        pg.display.set_caption('Railway Simulator')
        self.clock = pg.time.Clock()
        self.running = True
        self.state = GameState.MAIN_MENU
        self.create_main_menu()
        
    def create_main_menu(self):
        # TODO
        pass
    
    def change_state(self, state):
        self.state = state
        if state == GameState.MAIN_MENU:
            pass
        elif state == GameState.EXIT:
            self.running = False
    
    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000
            events = pg.event.get()
            
            self.handle_events(events)
            self.update(dt)
            self.render()
            
            pg.display.update()
        
        pg.quit()
        
    def handle_events(self, events):
        for event in events:
            if event.type == pg.QUIT:
                self.running = False
            elif event.type == pg.KEYDOWN:
                if event.key == pg.K_ESCAPE:
                    # TODO : back to main menu
                    pass
                
    def update(self, dt):
        if self.state == GameState.PLAYING:
            # TODO
            pass
        
    def render(self):
        self.screen.fill("#061036")
        if self.state == GameState.MAIN_MENU:
            pass
        elif self.state == GameState.SCENARIO_BUILDER:
            self.render_text("Scenario Builder")
        elif self.state == GameState.SCENARIO_SELECTION:
            self.render_text("Scenario Selection")
        elif self.state == GameState.PLAYING:
            self.render_text("Playing")
        
    def render_text(self, text):
        font = pg.font.SysFont("Arial", 40)
        surface = font.render(text, True, "#343a40")
        rect = surface.get_rect(center=self.screen.get_rect().center)
        self.screen.blit(surface, rect)

if __name__ == "__main__":
    Game().run()