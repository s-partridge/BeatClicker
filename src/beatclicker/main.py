"""
Entry point for BeatClicker.

This module initializes PyGame and launches the main game loop.

Entry Point:
- main(): Initialize PyGame and start the game
"""

import sys

import pygame

from beatclicker.game import Game


def main() -> None:
    """
    Initialize PyGame and start the game.

    Initialize the PyGame library, create the game window, and run the main
    game loop until the user exits.
    """
    pygame.init()

    game = Game()
    game.run()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
