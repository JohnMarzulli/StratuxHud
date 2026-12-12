"""
Our own recent track on the scope.
"""

from common_utils import geo_math
from core_services import breadcrumbs
from rendering import colors, drawing
from views.scope_layers.scope_frame import ScopeFrame
from views.scope_layers.scope_layer import ScopeLayer

# Grows the search box a little so float rounding never drops a
# point right at the edge of the range circle.
SEARCH_SPAN_MARGIN = 1.001


def get_search_box(frame: ScopeFrame) -> tuple:
    """
    Our latitude and longitude, and how far (in degrees) a point can
    be from them and still be inside the outer ring:

        (our_latitude, our_longitude, latitude_span, longitude_span)

    longitude_span is None when the ring reaches over a pole, since
    then any longitude can be in range.
    """
    our_latitude = frame.orientation.position[0]
    our_longitude = frame.orientation.position[1]
    range_statute_miles = frame.display_to_statute(frame.scope_range.max_ring_range)
    latitude_span, longitude_span = geo_math.get_search_spans(
        our_latitude, range_statute_miles * SEARCH_SPAN_MARGIN
    )

    return our_latitude, our_longitude, latitude_span, longitude_span


class BreadcrumbLayer(ScopeLayer):
    """
    A green line along where we have been, fading with age, ending at
    our own aircraft.
    """

    def render(self, frame: ScopeFrame) -> None:
        breadcrumb_reports = breadcrumbs.INSTANCE.get_trail()
        breadcrumb_count = len(breadcrumb_reports)

        if not frame.has_position() or breadcrumb_count < 2:
            return

        current_heading = frame.orientation.get_precise_gps_heading()

        if current_heading is None or isinstance(current_heading, str):
            return

        line_width = self.canvas.line_width
        previous_position = None

        # The trail is an hour long but the scope may only be a few
        # miles across. A box around us that holds the whole range
        # circle rules out most points before any trig is done.
        our_latitude, our_longitude, latitude_span, longitude_span = get_search_box(frame)

        # While parked (or slow) many reports in a row are the same
        # position, so reuse the last point's screen position.
        last_coordinates = None
        last_screen_coords = None

        # The newest crumb is not drawn: the line finishes at our own
        # aircraft instead.
        for index in range(breadcrumb_count - 1):
            # Each crumb is faded by the age of the crumb after it.
            proportion = breadcrumb_reports[index + 1][1]
            is_too_old = proportion <= 0.0

            # If a point is skipped (too old or out of range) the line
            # must restart, or it would join across the gap.
            if is_too_old:
                previous_position = None
                continue

            coordinates = breadcrumb_reports[index][0]

            if coordinates == last_coordinates:
                screen_coords = last_screen_coords
            else:
                latitude_difference = abs(coordinates[0] - our_latitude)
                is_outside_search_box = latitude_difference > latitude_span

                # Longitude only matters if latitude didn't already
                # rule the point out (most of a long trail is).
                if not is_outside_search_box and longitude_span is not None:
                    # The short way around, so crossing the antimeridian
                    # (+180 to -180) is a small difference, not ~360.
                    longitude_difference = abs(
                        ((coordinates[1] - our_longitude + 180.0) % 360.0) - 180.0
                    )
                    is_outside_search_box = longitude_difference > longitude_span

                if is_outside_search_box:
                    screen_coords = None
                else:
                    distance = frame.distance_to(coordinates)
                    is_in_range = frame.is_in_range(distance)
                    screen_coords = (
                        frame.project(frame.bearing_to(coordinates), distance)
                        if is_in_range
                        else None
                    )

                last_coordinates = coordinates
                last_screen_coords = screen_coords

            if screen_coords is None:
                previous_position = None
                continue

            if previous_position is not None:
                faded_color = [int(component * proportion) for component in colors.GREEN]

                drawing.renderer.segment(
                    frame.framebuffer,
                    faded_color,
                    list(previous_position),
                    list(screen_coords),
                    width=line_width,
                )

            previous_position = screen_coords

        # Complete the line to our own aircraft.
        if previous_position is not None:
            drawing.renderer.segment(
                frame.framebuffer,
                list(colors.GREEN),
                list(previous_position),
                list(self.canvas.center),
                width=line_width,
            )
