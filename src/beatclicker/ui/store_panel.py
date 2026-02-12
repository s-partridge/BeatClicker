"""
Store panel component for BeatClicker.

This module provides the StorePanel component, which displays
purchasable instruments and handles purchase interactions.

Classes:
- StorePanel: Right-side store interface for purchasing instruments
"""

from typing import Tuple, Callable, List, Dict

import pygame

from beatclicker.ui.components import (
    Component, Panel, Label, Button,
    COLOR_PANEL_BG, COLOR_TEXT, COLOR_ACCENT_SECONDARY, COLOR_ACCENT_PRIMARY
)


# Layout constants
HEADER_HEIGHT = 50
ROW_HEIGHT = 70
ROW_PADDING = 10
BUTTON_WIDTH = 50
BUTTON_HEIGHT = 30

# Colors
COLOR_AFFORDABLE = COLOR_ACCENT_PRIMARY
COLOR_UNAFFORDABLE = (80, 80, 100)


class StorePanel(Component):
    """
    Store panel displaying purchasable instruments.

    Displays a list of instruments with their names, costs, owned counts,
    and buy buttons. Updates dynamically based on current currency and
    instrument state.

    :ivar width: The panel width in pixels
    :vartype width: int
    :ivar height: The panel height in pixels
    :vartype height: int
    :ivar panel: The background panel component
    :vartype panel: Panel
    :ivar header_label: The "Store" header label
    :vartype header_label: Label
    :ivar instrument_ids: List of available instrument IDs
    :vartype instrument_ids: List[str]
    :ivar name_labels: Name labels keyed by instrument ID
    :vartype name_labels: Dict[str, Label]
    :ivar info_labels: Info labels (cost/owned) keyed by instrument ID
    :vartype info_labels: Dict[str, Label]
    :ivar buy_buttons: Buy buttons keyed by instrument ID
    :vartype buy_buttons: Dict[str, Button]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 width: int, height: int,
                 get_instrument_types: Callable[[], List[str]],
                 get_instrument_name: Callable[[str], str],
                 get_instrument_cost: Callable[[str], int],
                 get_instrument_income: Callable[[str], int],
                 get_owned_count: Callable[[str], int],
                 can_afford: Callable[[int], bool],
                 on_purchase: Callable[[str], None]) -> None:
        """
        Initialize the store panel with instrument data callbacks.

        :param surface: The PyGame surface to draw on
        :type surface: pygame.Surface
        :param position: The (x, y) position of the panel
        :type position: Tuple[int, int]
        :param width: The panel width in pixels
        :type width: int
        :param height: The panel height in pixels
        :type height: int
        :param get_instrument_types: Return list of all instrument IDs
        :type get_instrument_types: Callable[[], List[str]]
        :param get_instrument_name: Return display name for instrument
        :type get_instrument_name: Callable[[str], str]
        :param get_instrument_cost: Return current cost for instrument
        :type get_instrument_cost: Callable[[str], int]
        :param get_instrument_income: Return income per beat for instrument
        :type get_instrument_income: Callable[[str], int]
        :param get_owned_count: Return owned count for instrument
        :type get_owned_count: Callable[[str], int]
        :param can_afford: Return whether player can afford amount
        :type can_afford: Callable[[int], bool]
        :param on_purchase: Callback when purchasing an instrument
        :type on_purchase: Callable[[str], None]
        """
        super().__init__(surface, position)
        self.width = width
        self.height = height

        # Store callbacks
        self.get_instrument_types = get_instrument_types
        self.get_instrument_name = get_instrument_name
        self.get_instrument_cost = get_instrument_cost
        self.get_instrument_income = get_instrument_income
        self.get_owned_count = get_owned_count
        self.can_afford = can_afford
        self.on_purchase = on_purchase

        # Create background panel
        self.panel = Panel(
            surface=surface,
            position=position,
            width=width,
            height=height,
            bg_color=COLOR_PANEL_BG,
            border_color=COLOR_ACCENT_SECONDARY,
            border_width=2
        )

        # Create header label
        header_x = position[0] + 20
        header_y = position[1] + 15
        self.header_label = Label(
            surface=surface,
            position=(header_x, header_y),
            text="Store",
            font_size=32,
            color=COLOR_TEXT
        )

        # Create instrument UI elements
        self.instrument_ids: List[str] = get_instrument_types()
        self.name_labels: Dict[str, Label] = {}
        self.info_labels: Dict[str, Label] = {}
        self.buy_buttons: Dict[str, Button] = {}
        self.purchase_callbacks: Dict[str, Callable[[], None]] = {}

        self._set_up_instrument_rows()

    def _set_up_instrument_rows(self) -> None:
        """
        Create UI elements for each instrument.
        """
        base_y = self.position[1] + HEADER_HEIGHT

        for i, instrument_id in enumerate(self.instrument_ids):
            row_y = base_y + i * ROW_HEIGHT + ROW_PADDING

            # Name label (includes income info)
            name = self.get_instrument_name(instrument_id)
            income = self.get_instrument_income(instrument_id)
            name_text = f"{name} (+{income}/beat)"
            name_label = Label(
                surface=self.surface,
                position=(self.position[0] + 15, row_y),
                text=name_text,
                font_size=20,
                color=COLOR_TEXT
            )
            self.name_labels[instrument_id] = name_label

            # Info label (cost and owned count)
            info_label = Label(
                surface=self.surface,
                position=(self.position[0] + 15, row_y + 22),
                text="",
                font_size=18,
                color=(180, 180, 180)
            )
            self.info_labels[instrument_id] = info_label

            # Buy button
            button_x = self.position[0] + self.width - BUTTON_WIDTH - 15
            button_y = row_y + 5

            # Create purchase callback for this instrument
            purchase_callback = self._create_purchase_callback(instrument_id)
            self.purchase_callbacks[instrument_id] = purchase_callback

            buy_button = Button(
                surface=self.surface,
                position=(button_x, button_y),
                width=BUTTON_WIDTH,
                height=BUTTON_HEIGHT,
                text="Buy",
                on_click=purchase_callback,
                font_size=18,
                bg_color=COLOR_AFFORDABLE
            )
            self.buy_buttons[instrument_id] = buy_button

    def _create_purchase_callback(self,
                                  instrument_id: str) -> Callable[[], None]:
        """
        Create a purchase callback function for a specific instrument.

        :param instrument_id: The instrument ID to purchase
        :type instrument_id: str
        :returns: Callback function that purchases the instrument
        :rtype: Callable[[], None]
        """
        def purchase_callback() -> None:
            cost = self.get_instrument_cost(instrument_id)
            if self.can_afford(cost):
                self.on_purchase(instrument_id)

        return purchase_callback

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Process a PyGame event, forwarding to buy buttons.

        :param event: The PyGame event to process
        :type event: pygame.event.Event
        """
        for button in self.buy_buttons.values():
            button.handle_event(event)

    def update(self, dt: int) -> None:
        """
        Update the store panel, refreshing displayed information.

        :param dt: Delta time in milliseconds since last frame
        :type dt: int
        """
        for instrument_id in self.instrument_ids:
            cost = self.get_instrument_cost(instrument_id)
            owned = self.get_owned_count(instrument_id)
            affordable = self.can_afford(cost)

            # Update info label
            info_text = f"Cost: {cost}  |  Owned: {owned}"
            self.info_labels[instrument_id].set_text(info_text)

            # Update button color based on affordability
            if affordable:
                self.buy_buttons[instrument_id].bg_color = COLOR_AFFORDABLE
            else:
                self.buy_buttons[instrument_id].bg_color = COLOR_UNAFFORDABLE

    def draw(self) -> None:
        """
        Render the store panel to its surface.
        """
        self.panel.draw()
        self.header_label.draw()

        for instrument_id in self.instrument_ids:
            self.name_labels[instrument_id].draw()
            self.info_labels[instrument_id].draw()
            self.buy_buttons[instrument_id].draw()
