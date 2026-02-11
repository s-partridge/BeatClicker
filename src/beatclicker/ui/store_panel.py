"""
Store panel component for BeatClicker.

This module provides the StorePanel component, which displays
purchasable instruments and handles purchase interactions.

Classes:
- StorePanel: Right-side store interface for purchasing instruments
"""

from typing import Tuple, Callable, List, Dict

import pygame

from beatclicker.core.instrument_manager import InstrumentType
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
    :ivar instrument_types: List of available instrument types
    :vartype instrument_types: List[InstrumentType]
    :ivar name_labels: Name labels keyed by instrument type
    :vartype name_labels: Dict[InstrumentType, Label]
    :ivar info_labels: Info labels (cost/owned) keyed by instrument type
    :vartype info_labels: Dict[InstrumentType, Label]
    :ivar buy_buttons: Buy buttons keyed by instrument type
    :vartype buy_buttons: Dict[InstrumentType, Button]
    """

    def __init__(self, surface: pygame.Surface, position: Tuple[int, int],
                 width: int, height: int,
                 get_instrument_types: Callable[[], List[InstrumentType]],
                 get_instrument_name: Callable[[InstrumentType], str],
                 get_instrument_cost: Callable[[InstrumentType], int],
                 get_instrument_income: Callable[[InstrumentType], int],
                 get_owned_count: Callable[[InstrumentType], int],
                 can_afford: Callable[[int], bool],
                 on_purchase: Callable[[InstrumentType], None]) -> None:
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
        :param get_instrument_types: Return list of all instrument types
        :type get_instrument_types: Callable[[], List[InstrumentType]]
        :param get_instrument_name: Return display name for instrument
        :type get_instrument_name: Callable[[InstrumentType], str]
        :param get_instrument_cost: Return current cost for instrument
        :type get_instrument_cost: Callable[[InstrumentType], int]
        :param get_instrument_income: Return income per beat for instrument
        :type get_instrument_income: Callable[[InstrumentType], int]
        :param get_owned_count: Return owned count for instrument
        :type get_owned_count: Callable[[InstrumentType], int]
        :param can_afford: Return whether player can afford amount
        :type can_afford: Callable[[int], bool]
        :param on_purchase: Callback when purchasing an instrument
        :type on_purchase: Callable[[InstrumentType], None]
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
        self.instrument_types = get_instrument_types()
        self.name_labels: Dict[InstrumentType, Label] = {}
        self.info_labels: Dict[InstrumentType, Label] = {}
        self.buy_buttons: Dict[InstrumentType, Button] = {}
        self.purchase_callbacks: Dict[InstrumentType, Callable[[], None]] = {}

        self._set_up_instrument_rows()

    def _set_up_instrument_rows(self) -> None:
        """
        Create UI elements for each instrument type.
        """
        base_y = self.position[1] + HEADER_HEIGHT

        for i, instrument_type in enumerate(self.instrument_types):
            row_y = base_y + i * ROW_HEIGHT + ROW_PADDING

            # Name label (includes income info)
            name = self.get_instrument_name(instrument_type)
            income = self.get_instrument_income(instrument_type)
            name_text = f"{name} (+{income}/beat)"
            name_label = Label(
                surface=self.surface,
                position=(self.position[0] + 15, row_y),
                text=name_text,
                font_size=20,
                color=COLOR_TEXT
            )
            self.name_labels[instrument_type] = name_label

            # Info label (cost and owned count)
            info_label = Label(
                surface=self.surface,
                position=(self.position[0] + 15, row_y + 22),
                text="",
                font_size=18,
                color=(180, 180, 180)
            )
            self.info_labels[instrument_type] = info_label

            # Buy button
            button_x = self.position[0] + self.width - BUTTON_WIDTH - 15
            button_y = row_y + 5

            # Create purchase callback for this instrument type
            purchase_callback = self._create_purchase_callback(instrument_type)
            self.purchase_callbacks[instrument_type] = purchase_callback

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
            self.buy_buttons[instrument_type] = buy_button

    def _create_purchase_callback(self,
                                  instrument_type: InstrumentType) -> Callable[[], None]:
        """
        Create a purchase callback function for a specific instrument type.

        :param instrument_type: The instrument type to purchase
        :type instrument_type: InstrumentType
        :returns: Callback function that purchases the instrument
        :rtype: Callable[[], None]
        """
        def purchase_callback() -> None:
            cost = self.get_instrument_cost(instrument_type)
            if self.can_afford(cost):
                self.on_purchase(instrument_type)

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
        for instrument_type in self.instrument_types:
            cost = self.get_instrument_cost(instrument_type)
            owned = self.get_owned_count(instrument_type)
            affordable = self.can_afford(cost)

            # Update info label
            info_text = f"Cost: {cost}  |  Owned: {owned}"
            self.info_labels[instrument_type].set_text(info_text)

            # Update button color based on affordability
            if affordable:
                self.buy_buttons[instrument_type].bg_color = COLOR_AFFORDABLE
            else:
                self.buy_buttons[instrument_type].bg_color = COLOR_UNAFFORDABLE

    def draw(self) -> None:
        """
        Render the store panel to its surface.
        """
        self.panel.draw()
        self.header_label.draw()

        for instrument_type in self.instrument_types:
            self.name_labels[instrument_type].draw()
            self.info_labels[instrument_type].draw()
            self.buy_buttons[instrument_type].draw()
