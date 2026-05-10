import pygame


def load_font(size: int) -> pygame.font.Font:
    for name in ("arial", "segoeui", "calibri"):
        font = pygame.font.SysFont(name, size)
        if font:
            return font
    return pygame.font.Font(None, size)


def distance(a: pygame.Vector2, b: pygame.Vector2) -> float:
    return (a - b).length()
