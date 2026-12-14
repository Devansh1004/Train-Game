import pygame as pg
from button import button
from config import FPS, WINDOW_SIZE, MAINMENU_BUTTON_HEIGHT, MAINMENU_BUTTON_WIDTH, MAINMENU_BUTTON_COLOR, MAINMENU_BUTTON_HOVER_COLOR

def main():
    pg.init()
    screen = pg.display.set_mode(size = WINDOW_SIZE, flags = pg.RESIZABLE)
    clock = pg.time.Clock()
    print("STARTING pg")
    running = True
    while running:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
      
        pg.display.update()
        clock.tick(FPS)
        
    pg.quit()
    print("EXITED pg")

if __name__ == "__main__":
    main()