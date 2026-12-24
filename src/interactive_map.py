"""
INTERACTIVE MAP MODULE
======================
Interactive visualisation with keyboard control.

MAIN TASKS:
1. Show the map with the current position
2. Handle keyboard input
3. Visualise the navigation in real time

CONTROLS:
    ↑ (up arrow)      : go straight
    ← (left arrow)    : turn left
    → (right arrow)   : turn right
    ↓ (down arrow)    : turn around
    Q                 : quit
    I                 : show information
"""

import matplotlib.pyplot as plt
import osmnx as ox
import config
from matplotlib.patches import Circle, FancyArrowPatch
import numpy as np


class InteractiveMap:
    """
    Class for the interactive map visualisation with navigation.

    STRUCTURE:
        - Uses matplotlib for drawing
        - Connects keyboard events to the navigator
        - Updates the map in real time
    """

    def __init__(self, graph, navigator):
        """
        Initialises the interactive map.

        PARAMETERS:
            graph: The street graph
            navigator: Navigator instance with the current position
        """
        self.graph = graph
        self.navigator = navigator

        # Create the matplotlib figure and axes
        self.fig = plt.figure(figsize=config.FIGURE_SIZE)

        # Main map (takes up all the space)
        self.ax = self.fig.add_subplot(111)

        # Zoom inset (small view in the upper right corner)
        # Position: [left, bottom, width, height] as fractions of the figure
        self.ax_inset = self.fig.add_axes([0.65, 0.65, 0.3, 0.3])
        self.ax_inset.set_facecolor('#F0F0F0')  # light grey background

        # matplotlib uses some keys itself (left arrow = "previous view").
        # These bindings get in the way here and are removed.
        manager = getattr(self.fig.canvas, "manager", None)
        if manager is not None and getattr(manager, "key_press_handler_id", None) is not None:
            self.fig.canvas.mpl_disconnect(manager.key_press_handler_id)

        # Register the event handler for key presses
        # Every time a key is pressed, self.on_key_press is called
        self.fig.canvas.mpl_connect('key_press_event', self.on_key_press)

        # The street network is drawn only ONCE. Everything that changes per step
        # (position, arrow, exits) is remembered here so it can be cleared away.
        self.base_drawn = False
        self.moving_parts = []

        if config.DEBUG_MODE:
            print("\nInteraktive Karte initialisiert")
            print("   Steuerung:")
            print("   ↑ = Geradeaus | ← = Links | → = Rechts | ↓ = Zurück")
            print("   I = Info | Q = Beenden\n")


    def draw_base_map(self):
        """
        Draws the base map (streets and junctions).

        STEPS:
            1. Draw the street network (first time only)
            2. Clear away the markers of the previous step
            3. Update the title
        """

        if not self.base_drawn:
            ox.plot_graph(
                self.graph,
                ax=self.ax,
                node_color=config.COLOR_NODES,
                node_size=config.NODE_SIZE,
                edge_color=config.COLOR_EDGES,
                edge_linewidth=0.5,
                bgcolor=config.COLOR_BACKGROUND,
                show=False,
                close=False
            )
            self.base_drawn = True

        for part in self.moving_parts:
            part.remove()
        self.moving_parts = []

        # Title with statistics
        stats = self.navigator.get_statistics()
        title = (f"{config.CITY_NAME}\n"
                f"Position: Knoten {self.navigator.current_node} | "
                f"Strecke: {stats['total_distance_km']:.2f} km | "
                f"Kreuzungen: {stats['visited_nodes']}")

        self.ax.set_title(title, fontsize=12, pad=20)


    def draw_position(self):
        """
        Draws the current position and heading.

        VISUALISATION:
            - Large red circle = current position
            - Arrow = heading
            - Visited nodes are marked green
        """

        # Get the current position
        pos = self.navigator.get_current_position()
        node = pos['node']
        coords = pos['coords']
        heading = pos['heading']

        # Get the GPS coordinates of the node
        # OSM stores: node['x'] = longitude, node['y'] = latitude
        y = self.graph.nodes[node]['y']  # latitude (north-south)
        x = self.graph.nodes[node]['x']  # longitude (east-west)

        # Draw visited nodes in green (all except the current position)
        visited = [self.graph.nodes[n] for n in self.navigator.visited_nodes[:-1]]
        self.moving_parts += self.ax.plot([n['x'] for n in visited], [n['y'] for n in visited],
                                          'o', color='#00FF00', markersize=3, zorder=5)

        # Draw the current position as a large red circle
        self.moving_parts += self.ax.plot(x, y, 'o', color='#FF0000', markersize=7, zorder=10,
                                          markeredgecolor='white', markeredgewidth=2)

        # Draw the direction arrow
        # Calculate the arrow's end point from the heading
        arrow_length = 0.001  # in GPS coordinates (about 100 m)

        # Convert the compass direction to Cartesian coordinates
        # 0° = north = +y direction
        # 90° = east = +x direction
        heading_rad = np.radians(heading)
        dx = arrow_length * np.sin(heading_rad)  # east-west component
        dy = arrow_length * np.cos(heading_rad)  # north-south component

        # Draw the arrow
        arrow = FancyArrowPatch(
            (x, y), (x + dx, y + dy),
            arrowstyle='->', mutation_scale=5,
            color='yellow', linewidth=2, zorder=11
        )
        self.moving_parts.append(self.ax.add_patch(arrow))

        # Draw the available directions
        self._draw_available_directions()


    def _draw_available_directions(self):
        """
        Shows the available exits at a junction.

        VISUALISATION:
            - Green lines to possible destinations
        """

        directions = self.navigator.get_available_directions()
        current = self.navigator.current_node

        cy = self.graph.nodes[current]['y']
        cx = self.graph.nodes[current]['x']

        # Show every available direction
        for direction_name, target_node in directions.items():
            if target_node is not None:
                # Get the destination coordinates
                ty = self.graph.nodes[target_node]['y']
                tx = self.graph.nodes[target_node]['x']

                # Draw a green line
                self.moving_parts += self.ax.plot([cx, tx], [cy, ty], 'g-',
                                                  linewidth=2, alpha=0.6, zorder=4)


    def draw_zoom_inset(self):
        """
        Draws a magnified view of the current position in the corner.

        PURPOSE:
            Details are not recognisable on large maps.
            This inset zooms in on the current junction.

        VISUALISATION:
            - Shows only the immediate surroundings (about 200 m radius)
            - Current position large and clear
            - Available directions clearly labelled
            - Direction arrow easy to see
        """

        # Clear the old content
        self.ax_inset.clear()

        # Get the current position
        pos = self.navigator.get_current_position()
        node = pos['node']
        heading = pos['heading']

        y = self.graph.nodes[node]['y']
        x = self.graph.nodes[node]['x']

        # Define the zoom radius (in GPS coordinates)
        # 0.002° is about 200 m
        zoom_radius = 0.002

        # Set the limits of the magnified view
        self.ax_inset.set_xlim(x - zoom_radius, x + zoom_radius)
        self.ax_inset.set_ylim(y - zoom_radius, y + zoom_radius)

        # Draw the relevant streets in the zoom area
        # (only the edges that start at the current position)
        directions = self.navigator.get_available_directions()
        current = self.navigator.current_node

        cy = self.graph.nodes[current]['y']
        cx = self.graph.nodes[current]['x']

        # Draw the available routes as thick lines
        for direction_name, target_node in directions.items():
            if target_node is not None:
                ty = self.graph.nodes[target_node]['y']
                tx = self.graph.nodes[target_node]['x']

                # Colour depends on the direction
                color_map = {
                    'straight': '#00AA00',  # green
                    'left': '#0066FF',      # blue
                    'right': '#FF6600',     # orange
                    'back': '#888888'       # grey
                }
                color = color_map.get(direction_name, '#000000')

                # Check whether the destination node is inside the zoom area
                in_bounds = (x - zoom_radius <= tx <= x + zoom_radius and
                           y - zoom_radius <= ty <= y + zoom_radius)

                # Calculate the direction vector
                dx_full = tx - cx
                dy_full = ty - cy
                length = np.sqrt(dx_full**2 + dy_full**2)

                if length > 0:
                    # Normalise the direction
                    dx_norm = dx_full / length
                    dy_norm = dy_full / length

                    if not in_bounds:
                        # Destination node outside: clip the line at the zoom border
                        # line up to 85% of the zoom radius (slightly inside)
                        clip_length = zoom_radius * 0.85
                        tx_clipped = cx + dx_norm * clip_length
                        ty_clipped = cy + dy_norm * clip_length

                        # Draw the clipped line with a dashed end
                        self.ax_inset.plot([cx, tx_clipped], [cy, ty_clipped],
                                         color=color, linewidth=4, alpha=0.7,
                                         linestyle='--', zorder=2)

                        # Draw an arrow at the end (shows that the street continues)
                        arrow_start = 0.0002
                        arrow_tip = FancyArrowPatch(
                            (tx_clipped - dx_norm * arrow_start, ty_clipped - dy_norm * arrow_start),
                            (tx_clipped, ty_clipped),
                            arrowstyle='->', mutation_scale=20,
                            color=color, linewidth=3, zorder=3
                        )
                        self.ax_inset.add_patch(arrow_tip)

                    else:
                        # Destination node is inside the zoom area: draw a normal line
                        self.ax_inset.plot([cx, tx], [cy, ty], color=color,
                                         linewidth=4, alpha=0.7, zorder=2)

                        # Draw the destination node
                        self.ax_inset.plot(tx, ty, 'o', color=color,
                                         markersize=12, zorder=3)

                    # Label at the start of the line (close to the current position)
                    # This way it always stays inside the zoom area
                    label_dist = 0.0004  # distance from the centre
                    label_x = cx + dx_norm * label_dist
                    label_y = cy + dy_norm * label_dist

                    # Label
                    label_map = {
                        'straight': 'GERADEAUS',
                        'left': 'LINKS',
                        'right': 'RECHTS',
                        'back': 'ZURÜCK'
                    }
                    label = label_map.get(direction_name, '?')

                    self.ax_inset.text(label_x, label_y, label, fontsize=9,
                                     color=color, fontweight='bold',
                                     ha='center', va='center',
                                     bbox=dict(boxstyle='round,pad=0.3',
                                             facecolor='white', alpha=0.9,
                                             edgecolor=color, linewidth=1.5),
                                     zorder=4)

        # Draw the current position as a large red circle
        self.ax_inset.plot(x, y, 'o', color='#FF0000', markersize=20, zorder=10,
                         markeredgecolor='white', markeredgewidth=3)

        # Draw the direction arrow (larger than on the main map)
        arrow_length = 0.0008
        heading_rad = np.radians(heading)
        dx = arrow_length * np.sin(heading_rad)
        dy = arrow_length * np.cos(heading_rad)

        arrow = FancyArrowPatch(
            (x, y), (x + dx, y + dy),
            arrowstyle='->', mutation_scale=40,
            color='yellow', linewidth=4, zorder=11
        )
        self.ax_inset.add_patch(arrow)

        # Title of the inset
        self.ax_inset.set_title('Zoom: Aktuelle Kreuzung', fontsize=10, pad=5)

        # Hide the axes (show only the map)
        self.ax_inset.set_xticks([])
        self.ax_inset.set_yticks([])

        # Frame around the inset
        for spine in self.ax_inset.spines.values():
            spine.set_edgecolor('black')
            spine.set_linewidth(2)


    def update(self):
        """
        Updates the whole map view.

        STEPS:
            1. Redraw the base map
            2. Draw the position
            3. Draw the zoom inset
            4. Refresh the display
        """
        self.draw_base_map()
        self.draw_position()

        # Draw the zoom inset only if it is enabled
        if config.SHOW_ZOOM_INSET:
            self.draw_zoom_inset()

        self.fig.canvas.draw()  # Important: force a refresh


    def on_key_press(self, event):
        """
        Event handler for keyboard input.

        PARAMETERS:
            event: KeyEvent from matplotlib, event.key = the key pressed

        AVAILABLE KEYS:
            'up'    : straight
            'left'  : left
            'right' : right
            'down'  : back
            'q'     : quit
            'i'     : show info
        """

        key = event.key

        if config.DEBUG_MODE:
            print(f"\n  Taste gedrückt: {key}")

        # Mapping of keys to directions
        key_to_direction = {
            'up': 'straight',
            'left': 'left',
            'right': 'right',
            'down': 'back'
        }

        # Navigation
        if key in key_to_direction:
            direction = key_to_direction[key]
            success = self.navigator.move(direction)

            if success:
                print(f"OK: Bewegung: {direction}")
                self.update()  # Redraw the map
            else:
                print(f"FEHLER: Bewegung '{direction}' nicht moeglich!")

        # Show info
        elif key == 'i':
            self._show_info()

        # Quit
        elif key == 'q':
            print("\nProgramm wird beendet...")
            plt.close(self.fig)

        # Unknown key
        else:
            if config.DEBUG_MODE:
                print(f"   INFO: Unbekannte Taste (ignoriert)")


    def _show_info(self):
        """
        Prints detailed information to the terminal.
        """
        print("\n" + "="*60)
        print("AKTUELLE INFORMATION")
        print("="*60)

        pos = self.navigator.get_current_position()
        stats = self.navigator.get_statistics()
        directions = self.navigator.get_available_directions()

        print(f"Position:")
        print(f"   Knoten-ID: {pos['node']}")
        print(f"   GPS: {pos['coords'][0]:.6f}, {pos['coords'][1]:.6f}")
        print(f"   Blickrichtung: {pos['heading']:.1f}°")

        print(f"\nStatistiken:")
        print(f"   Besuchte Kreuzungen: {stats['visited_nodes']}")
        print(f"   Gefahrene Strecke: {stats['total_distance_km']:.2f} km")

        print(f"\nVerfuegbare Richtungen:")
        for direction, node in directions.items():
            status = f"-> Knoten {node}" if node is not None else "Nicht verfuegbar"
            print(f"   {direction.capitalize():10s}: {status}")

        print("="*60 + "\n")


    def run(self):
        """
        Starts the interactive map.

        STEPS:
            1. Draw the initial map
            2. Show the window
            3. Wait for user interaction
        """

        print("\n" + "="*60)
        print("INTERAKTIVE NAVIGATION GESTARTET")
        print("="*60)
        print("Steuerung:")
        print("  ↑ (Pfeil hoch)  : Geradeaus")
        print("  ← (Pfeil links) : Links abbiegen")
        print("  → (Pfeil rechts): Rechts abbiegen")
        print("  ↓ (Pfeil runter): Umkehren")
        print("  I               : Informationen anzeigen")
        print("  Q               : Beenden")
        print("="*60 + "\n")

        # Draw the initial map
        self.update()

        # Show the window (blocks until the window is closed)
        plt.show()

        # After closing: final statistics
        print("\n" + "="*60)
        print("FINALE STATISTIKEN")
        print("="*60)
        stats = self.navigator.get_statistics()
        print(f"Besuchte Kreuzungen: {stats['visited_nodes']}")
        print(f"Gefahrene Strecke: {stats['total_distance_km']:.2f} km")
        print(f"Durchschn. pro Kreuzung: {stats['total_distance_km']/max(stats['visited_nodes']-1, 1):.2f} km")
        print("="*60 + "\n")


# ============================================================================
# TEST CODE
# ============================================================================

if __name__ == "__main__":
    print("TEST: interactive_map.py")
    print("⚠️ Kann nicht alleinstehend getestet werden")
    print("   → Benötigt Graph und Navigator")
    print("   → Nutze main.py mit Phase 2")
