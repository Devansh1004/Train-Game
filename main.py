import pygame as pg
from button import button

def main():
    pg.init()
    screen = pg.display.set_mode(size = (1280, 720), flags = pg.RESIZABLE | pg.SCALED)
    clock = pg.time.Clock()
    print("STARTING pg")
    running = True
    while running:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
      
        pg.display.update()
        clock.tick(120)
        
    pg.quit()
    print("EXITED pg")

if __name__ == "__main__":
    main()