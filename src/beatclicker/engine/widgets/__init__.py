"""
Widget infrastructure for UI elements.

This package provides the base classes for building UI widget hierarchies.
Widgets handle events, update state, and render to surfaces. The hierarchy
supports composition via components and automatic lifecycle management.

Classes
-------

Base Classes:
    Widget: ABC for all UI elements
    Container: ABC for widgets that own children
    ReadOnlyView: ABC for display-only widgets

Concrete Widgets:
    Label: Simple text display
    Panel: Container with background
    Button: Clickable widget with callback

Z-Index Constants:
    Z_BACKGROUND, Z_CONTENT, Z_OVERLAY, Z_PANEL, Z_MENU, Z_DROPDOWN, Z_MODAL

Color Constants:
    COLOR_TEXT, COLOR_PANEL_BG, COLOR_ACCENT_PRIMARY, COLOR_ACCENT_SECONDARY
"""

from beatclicker.engine.widgets.widget import (
    Widget,
    Z_BACKGROUND,
    Z_CONTENT,
    Z_OVERLAY,
    Z_PANEL,
    Z_MENU,
    Z_DROPDOWN,
    Z_MODAL,
)
from beatclicker.engine.widgets.container import Container
from beatclicker.engine.widgets.readonly_view import ReadOnlyView
from beatclicker.engine.widgets.widgets import (
    Label,
    Panel,
    Button,
    COLOR_TEXT,
    COLOR_PANEL_BG,
    COLOR_ACCENT_PRIMARY,
    COLOR_ACCENT_SECONDARY,
)

__all__ = [
    # Base classes
    "Widget",
    "Container",
    "ReadOnlyView",
    # Concrete widgets
    "Label",
    "Panel",
    "Button",
    # Z-index constants
    "Z_BACKGROUND",
    "Z_CONTENT",
    "Z_OVERLAY",
    "Z_PANEL",
    "Z_MENU",
    "Z_DROPDOWN",
    "Z_MODAL",
    # Color constants
    "COLOR_TEXT",
    "COLOR_PANEL_BG",
    "COLOR_ACCENT_PRIMARY",
    "COLOR_ACCENT_SECONDARY",
]
