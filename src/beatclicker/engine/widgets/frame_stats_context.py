"""
Performance overlay showing the frame rate and where each frame's time goes.

Classes:
    FrameStatsContext: WidgetContext that displays Chrono's frame timings
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from beatclicker.engine.systems.frame_timings import FramePhase
from beatclicker.engine.widgets.widget import Z_MODAL
from beatclicker.engine.widgets.widget_context import WidgetContext
from beatclicker.engine.widgets.widgets import Label, Panel

if TYPE_CHECKING:
    from beatclicker.engine.systems.chrono import Chrono


# Seconds between text changes, slow enough to read
REFRESH_INTERVAL = 0.5

# Paint order, above everything else including modals
Z_FRAME_STATS = Z_MODAL + 100

# Panel layout, in pixels
PANEL_WIDTH = 260
PANEL_PADDING = 8
ROW_HEIGHT = 18
FONT_SIZE = 20

# Distance of each text column from the panel's left edge, in pixels
NAME_COLUMN = PANEL_PADDING
AVERAGE_COLUMN = 75
DETAIL_COLUMN = 145

MILLISECONDS_PER_SECOND = 1000.0


class FrameStatsContext(WidgetContext):
    """
    WidgetContext that displays Chrono's frame timings.

    Shows the frame rate, then the average and worst time per frame spent
    updating, drawing, and showing the finished frame. The last row is all of a frame's work, including
    input events, with the share of the frame budget it uses. The share is
    left out when the frame rate is uncapped, since there is no budget.

    Drawing the overlay is part of drawing the frame, so its own cost is
    included while it is visible.

    Possess it with a VisibilityController to show and hide it with an action.

    Instance Variables
    ==================

    :ivar _chrono: The timing system to report on
    :vartype _chrono: Chrono
    :ivar _since_refresh: Seconds since the text last changed
    :vartype _since_refresh: float
    :ivar _fps_label: Frame rate text
    :vartype _fps_label: Label
    :ivar _update_labels: Average and worst update time text
    :vartype _update_labels: tuple[Label, Label]
    :ivar _draw_labels: Average and worst draw time text
    :vartype _draw_labels: tuple[Label, Label]
    :ivar _present_labels: Average and worst time showing the frame, as text
    :vartype _present_labels: tuple[Label, Label]
    :ivar _work_labels: Average work time and budget share text
    :vartype _work_labels: tuple[Label, Label]
    """

    def __init__(self, chrono: Chrono, position: tuple[int, int] = (8, 8),
                 visible: bool = True, name: str | None = None) -> None:
        """
        Initialize the overlay.

        :param chrono: The timing system to report on
        :type chrono: Chrono
        :param position: The panel's top left corner on screen, in pixels.
                         Defaults to (8, 8).
        :type position: tuple[int, int]
        :param visible: Whether the overlay starts out shown. Defaults to True.
        :type visible: bool
        :param name: Human-readable name. Defaults to class name.
        :type name: str or None
        """
        # One row for the frame rate and one for each of update, draw, present,
        # and work
        panel = Panel(position, PANEL_WIDTH, 5 * ROW_HEIGHT + 2 * PANEL_PADDING)
        super().__init__(root=panel, z_index=Z_FRAME_STATS, name=name)
        self.visible = visible
        self._chrono: Chrono = chrono

        # Start due for a refresh, so the first visible frame has text
        self._since_refresh: float = REFRESH_INTERVAL

        self._fps_label: Label = _add_label(panel, NAME_COLUMN, 0)
        self._update_labels: tuple[Label, Label] = _add_row(panel, 1, "Update")
        self._draw_labels: tuple[Label, Label] = _add_row(panel, 2, "Draw")
        self._present_labels: tuple[Label, Label] = _add_row(panel, 3, "Present")
        self._work_labels: tuple[Label, Label] = _add_row(panel, 4, "Work")

    def _on_update(self, dt: float) -> None:
        """
        Refresh the text when it is due.

        :param dt: Elapsed time since last frame, in seconds
        :type dt: float
        """
        super()._on_update(dt)

        # Stay due while hidden, so the text is current as soon as it is shown
        if not self.visible:
            self._since_refresh = REFRESH_INTERVAL
            return

        self._since_refresh += dt
        if self._since_refresh >= REFRESH_INTERVAL:
            self._since_refresh = 0.0
            self._refresh()

    def _refresh(self) -> None:
        """
        Set every label from the current timings.
        """
        timings = self._chrono.timings
        self._fps_label.set_text(f"{timings.fps:.0f} FPS")

        self._show_phases(self._update_labels, FramePhase.FIXED_UPDATE, FramePhase.UPDATE)
        self._show_phases(self._draw_labels, FramePhase.RENDER)
        self._show_phases(self._present_labels, FramePhase.PRESENT)

        work_label, share_label = self._work_labels
        work_time = timings.get_average_time()
        work_label.set_text(_format_time(work_time))

        budget = self._chrono.frame_budget
        share_label.set_text("" if budget is None else f"{work_time / budget:.0%} of frame")

    def _show_phases(self, labels: tuple[Label, Label], *phases: FramePhase) -> None:
        """
        Show the average and worst time of some phases, combined.

        :param labels: The labels for the average and the worst time
        :type labels: tuple[Label, Label]
        :param phases: The phases to combine
        :type phases: FramePhase
        """
        average_label, worst_label = labels
        average_label.set_text(_format_time(self._chrono.timings.get_average_time(*phases)))
        worst_time = self._chrono.timings.get_worst_time(*phases)
        worst_label.set_text(f"worst {_format_time(worst_time)}")


def _format_time(seconds: float) -> str:
    """
    Format a time in milliseconds.

    :param seconds: The time in seconds
    :type seconds: float
    :returns: The formatted time, such as "8.1 ms"
    :rtype: str
    """
    return f"{seconds * MILLISECONDS_PER_SECOND:.1f} ms"


def _add_label(panel: Panel, column: int, row: int, text: str = "") -> Label:
    """
    Add a label to a panel at a column and row.

    :param panel: The panel to add to
    :type panel: Panel
    :param column: Distance from the panel's left edge, in pixels
    :type column: int
    :param row: Row number, counted from the top
    :type row: int
    :param text: The label's text. Defaults to empty string.
    :type text: str
    :returns: The new label
    :rtype: Label
    """
    left, top = panel.position
    label = Label((left + column, top + PANEL_PADDING + row * ROW_HEIGHT), text, FONT_SIZE)
    panel.add_child(label)
    return label


def _add_row(panel: Panel, row: int, name: str) -> tuple[Label, Label]:
    """
    Add a named row with two empty values to a panel.

    :param panel: The panel to add to
    :type panel: Panel
    :param row: Row number, counted from the top
    :type row: int
    :param name: The row's name
    :type name: str
    :returns: The labels for the average and for the detail beside it
    :rtype: tuple[Label, Label]
    """
    _add_label(panel, NAME_COLUMN, row, name)
    return _add_label(panel, AVERAGE_COLUMN, row), _add_label(panel, DETAIL_COLUMN, row)
