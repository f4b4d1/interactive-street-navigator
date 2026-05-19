"""
INTERACTIVE MAP AUTO MODUL
===========================
Erweiterte interaktive Visualisierung für Auto-Navigation.

UNTERSCHIED zu interactive_map.py:
- Zeigt Auto-Navigator Status
- Zeigt Kommandofolge
- Zeigt Sackgassen
- Timer für kontinuierlichen Modus
- Stepper-Steuerung
"""

import matplotlib.pyplot as plt
import matplotlib.animation as animation
import osmnx as ox
import config
from matplotlib.patches import FancyArrowPatch
import numpy as np


class InteractiveMapAuto:
    """
    Interaktive Karte für Auto-Navigation.

    FEATURES:
    - Alle Features von InteractiveMap
    - + Kommandofolge-Anzeige
    - + Sackgassen-Markierung
    - + Automatischer Timer (continuous mode)
    - + Stepper-Steuerung
    """

    def __init__(self, graph, navigator, auto_navigator):
        """
        Initialisiert die interaktive Auto-Karte.

        PARAMETER:
            graph: Der Straßen-Graph
            navigator: Navigator-Instanz
            auto_navigator: AutoNavigator-Instanz
        """
        self.graph = graph
        self.navigator = navigator
        self.auto_navigator = auto_navigator

        # Matplotlib Figure und Axes erstellen
        self.fig = plt.figure(figsize=config.FIGURE_SIZE)

        # Hauptkarte
        self.ax = self.fig.add_subplot(111)

        # Zoom-Inset (falls aktiviert)
        if config.SHOW_ZOOM_INSET:
            self.ax_inset = self.fig.add_axes([0.65, 0.65, 0.3, 0.3])
            self.ax_inset.set_facecolor('#F0F0F0')

        # Event-Handler für Tasteneingaben
        self.fig.canvas.mpl_connect('key_press_event', self.on_key_press)

        # Timer für automatische Schritte (nur im continuous mode)
        self.timer = None
        self.auto_step_delay = config.AUTO_STEP_DELAY if hasattr(config, 'AUTO_STEP_DELAY') else 0.5

        # Reset-Flag
        self.reset_requested = False

        if config.DEBUG_MODE:
            print("\nInteraktive Auto-Karte initialisiert")
            print("   Steuerung:")
            print("   SPACE = Naechster Schritt (Stepper)")
            print("   C = Continuous Mode")
            print("   P = Pause / Stepper Mode")
            print("   I = Info | Q = Beenden")
            print("   R = Reset (Neustart)\n")


    def draw_base_map(self):
        """Zeichnet die Grundkarte"""
        self.ax.clear()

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

        # Titel mit Statistiken
        stats = self.auto_navigator.get_auto_stats()
        mode_text = "STEPPER" if stats['is_stepper'] else "AUTO"
        pause_text = "(PAUSIERT)" if stats['is_paused'] else "(LAEUFT)"

        title = (f"{config.CITY_NAME}\n"
                f"Position: Knoten {self.navigator.current_node} | "
                f"Strecke: {stats['distance_km']:.2f}/{stats['max_distance_km']:.1f} km ({stats['progress_percent']:.0f}%) | "
                f"Modus: {mode_text} {pause_text}")

        self.ax.set_title(title, fontsize=12, pad=20)


    def draw_position(self):
        """Zeichnet Position, Historie und Sackgassen"""
        pos = self.navigator.get_current_position()
        node = pos['node']
        heading = pos['heading']

        y = self.graph.nodes[node]['y']
        x = self.graph.nodes[node]['x']

        # Zeichne besuchte Knoten grün
        for visited_node in self.navigator.visited_nodes[:-1]:
            vy = self.graph.nodes[visited_node]['y']
            vx = self.graph.nodes[visited_node]['x']
            self.ax.plot(vx, vy, 'o', color='#00FF00', markersize=3, zorder=5)

        # NEU: Zeichne Sackgassen als rote X
        for dead_end in self.auto_navigator.dead_end_nodes:
            dy = self.graph.nodes[dead_end]['y']
            dx = self.graph.nodes[dead_end]['x']
            self.ax.plot(dx, dy, 'X', color='#FF0000',
                        markersize=8, markeredgewidth=2, zorder=6)


        # Zeichne aktuelle Position als großen roten Kreis
        self.ax.plot(x, y, 'o', color='#FF0000', markersize=7, zorder=10,
                    markeredgecolor='white', markeredgewidth=2)

        # Zeichne Richtungspfeil
        arrow_length = 0.001
        heading_rad = np.radians(heading)
        dx_arrow = arrow_length * np.sin(heading_rad)
        dy_arrow = arrow_length * np.cos(heading_rad)

        arrow = FancyArrowPatch(
            (x, y), (x + dx_arrow, y + dy_arrow),
            arrowstyle='->', mutation_scale=5,
            color='yellow', linewidth=2, zorder=11
        )
        self.ax.add_patch(arrow)

        # Zeichne verfügbare Richtungen
        self._draw_available_directions()


    def _draw_available_directions(self):
        """Zeigt verfügbare Ausfahrten an"""
        directions = self.navigator.get_available_directions()
        current = self.navigator.current_node

        cy = self.graph.nodes[current]['y']
        cx = self.graph.nodes[current]['x']

        for direction_name, target_node in directions.items():
            if target_node is not None:
                ty = self.graph.nodes[target_node]['y']
                tx = self.graph.nodes[target_node]['x']

                self.ax.plot([cx, tx], [cy, ty], 'g-', linewidth=2, alpha=0.6, zorder=4)

                mid_x = (cx + tx) / 2
                mid_y = (cy + ty) / 2

                label_map = {
                    'straight': 'S',
                    'left': 'L',
                    'right': 'R',
                    'back': 'B'
                }
                label = label_map.get(direction_name, '?')

                self.ax.text(mid_x, mid_y, label, fontsize=7, color='green',
                           bbox=dict(boxstyle='round', facecolor='white', alpha=0.8),
                           ha='center', va='center', zorder=6)


    def draw_command_queue(self):
        """
        Zeigt Kommandofolge in oberer linker Ecke.

        ANZEIGE:
            Aktuell: LEFT
            Naechste: right, right, left
        """
        stats = self.auto_navigator.get_auto_stats()

        # Nächste 4 Kommandos (zirkulär)
        next_commands = []
        for i in range(1, 5):
            idx = (self.auto_navigator.command_index + i) % len(self.auto_navigator.commands)
            next_commands.append(self.auto_navigator.commands[idx])

        info_text = f"Aktuell: {stats['current_command'].upper()}\nNaechste: {', '.join(next_commands)}"

        self.ax.text(0.02, 0.98, info_text,
                    transform=self.ax.transAxes,
                    fontsize=10, verticalalignment='top',
                    bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.9),
                    zorder=100)


    def draw_zoom_inset(self):
        """Zeichnet gezoomte Ansicht (wie in interactive_map.py)"""
        if not config.SHOW_ZOOM_INSET:
            return

        self.ax_inset.clear()

        pos = self.navigator.get_current_position()
        node = pos['node']
        heading = pos['heading']

        y = self.graph.nodes[node]['y']
        x = self.graph.nodes[node]['x']

        zoom_radius = 0.002

        self.ax_inset.set_xlim(x - zoom_radius, x + zoom_radius)
        self.ax_inset.set_ylim(y - zoom_radius, y + zoom_radius)

        directions = self.navigator.get_available_directions()
        current = self.navigator.current_node

        cy = self.graph.nodes[current]['y']
        cx = self.graph.nodes[current]['x']

        # Zeichne Routen
        for direction_name, target_node in directions.items():
            if target_node is not None:
                ty = self.graph.nodes[target_node]['y']
                tx = self.graph.nodes[target_node]['x']

                color_map = {
                    'straight': '#00AA00',
                    'left': '#0066FF',
                    'right': '#FF6600',
                    'back': '#888888'
                }
                color = color_map.get(direction_name, '#000000')

                in_bounds = (x - zoom_radius <= tx <= x + zoom_radius and
                           y - zoom_radius <= ty <= y + zoom_radius)

                dx_full = tx - cx
                dy_full = ty - cy
                length = np.sqrt(dx_full**2 + dy_full**2)

                if length > 0:
                    dx_norm = dx_full / length
                    dy_norm = dy_full / length

                    if not in_bounds:
                        clip_length = zoom_radius * 0.85
                        tx_clipped = cx + dx_norm * clip_length
                        ty_clipped = cy + dy_norm * clip_length

                        self.ax_inset.plot([cx, tx_clipped], [cy, ty_clipped],
                                         color=color, linewidth=4, alpha=0.7,
                                         linestyle='--', zorder=2)

                        arrow_start = 0.0002
                        arrow_tip = FancyArrowPatch(
                            (tx_clipped - dx_norm * arrow_start, ty_clipped - dy_norm * arrow_start),
                            (tx_clipped, ty_clipped),
                            arrowstyle='->', mutation_scale=20,
                            color=color, linewidth=3, zorder=3
                        )
                        self.ax_inset.add_patch(arrow_tip)

                    else:
                        self.ax_inset.plot([cx, tx], [cy, ty], color=color,
                                         linewidth=4, alpha=0.7, zorder=2)

                        self.ax_inset.plot(tx, ty, 'o', color=color,
                                         markersize=12, zorder=3)

                    label_dist = 0.0004
                    label_x = cx + dx_norm * label_dist
                    label_y = cy + dy_norm * label_dist

                    label_map = {
                        'straight': 'GERADEAUS',
                        'left': 'LINKS',
                        'right': 'RECHTS',
                        'back': 'ZURUECK'
                    }
                    label = label_map.get(direction_name, '?')

                    self.ax_inset.text(label_x, label_y, label, fontsize=9,
                                     color=color, fontweight='bold',
                                     ha='center', va='center',
                                     bbox=dict(boxstyle='round,pad=0.3',
                                             facecolor='white', alpha=0.9,
                                             edgecolor=color, linewidth=1.5),
                                     zorder=4)

        # Aktuelle Position
        self.ax_inset.plot(x, y, 'o', color='#FF0000', markersize=20, zorder=10,
                         markeredgecolor='white', markeredgewidth=3)

        # Richtungspfeil
        arrow_length = 0.0008
        heading_rad = np.radians(heading)
        dx = arrow_length * np.sin(heading_rad)
        dy = arrow_length * np.cos(heading_rad)

        arrow = FancyArrowPatch(
            (x, y), (x + dx, y + dy),
            arrowstyle='->', mutation_scale=40,
            color='yellow', linewidth=4, zorder=11,
            edgecolor='black'
        )
        self.ax_inset.add_patch(arrow)

        self.ax_inset.set_title('Zoom: Aktuelle Kreuzung', fontsize=10, pad=5)
        self.ax_inset.set_xticks([])
        self.ax_inset.set_yticks([])

        for spine in self.ax_inset.spines.values():
            spine.set_edgecolor('black')
            spine.set_linewidth(2)


    def update(self):
        """Aktualisiert die gesamte Kartenansicht"""
        self.draw_base_map()
        self.draw_position()
        self.draw_command_queue()

        if config.SHOW_ZOOM_INSET:
            self.draw_zoom_inset()

        self.fig.canvas.draw()


    def auto_step_callback(self):
        """
        Callback für automatische Schritte (Timer).

        WIRD NUR IM CONTINUOUS MODE AUFGERUFEN.
        """
        if not self.auto_navigator.is_finished():
            # Führe Schritt aus
            continue_running = self.auto_navigator.step()

            # Aktualisiere Visualisierung
            self.update()

            if not continue_running:
                # Fertig!
                self.stop_auto_timer()
                self.show_final_stats()
        else:
            # Fertig!
            self.stop_auto_timer()
            self.show_final_stats()


    def start_auto_timer(self):
        """Startet automatischen Timer (continuous mode)"""
        if self.timer is None:
            self.timer = self.fig.canvas.new_timer(interval=int(self.auto_step_delay * 1000))
            self.timer.add_callback(self.auto_step_callback)
            self.timer.start()

            if config.DEBUG_MODE:
                print(f"Auto-Timer gestartet (Intervall: {self.auto_step_delay}s)")


    def stop_auto_timer(self):
        """Stoppt automatischen Timer"""
        if self.timer is not None:
            self.timer.stop()
            self.timer = None

            if config.DEBUG_MODE:
                print("Auto-Timer gestoppt")


    def on_key_press(self, event):
        """Event-Handler für Tasteneingaben"""
        key = event.key

        if config.DEBUG_MODE:
            print(f"\nTaste gedrueckt: {key}")

        # SPACE: Nächster Schritt (Stepper)
        if key == ' ':
            if self.auto_navigator.stepper_mode:
                self.auto_navigator.resume()
                continue_running = self.auto_navigator.step()
                self.update()

                if not continue_running:
                    self.show_final_stats()
            else:
                print("HINWEIS: SPACE nur im Stepper-Modus")

        # C: Continuous Mode
        elif key == 'c':
            if self.auto_navigator.stepper_mode:
                self.auto_navigator.toggle_stepper()
                self.start_auto_timer()
                print("Modus: CONTINUOUS (automatisch)")
            else:
                print("Bereits im Continuous-Modus")

        # P: Pause / Stepper Mode
        elif key == 'p':
            if not self.auto_navigator.stepper_mode:
                self.stop_auto_timer()
                self.auto_navigator.toggle_stepper()
                print("Modus: STEPPER (pausiert)")
            else:
                print("Bereits im Stepper-Modus")

        # I: Info
        elif key == 'i':
            self.auto_navigator.print_stats()

        # Q: Beenden
        elif key == 'q':
            print("\nProgramm wird beendet...")
            self.stop_auto_timer()
            plt.close(self.fig)

        # R: Reset (Neustart)
        elif key == 'r':
            print("\nRESET: Starte Auto-Navigation neu...")
            self.stop_auto_timer()

            # Frage nach neuer Konfiguration
            print("\n" + "-"*60)
            print("Neue Kommandofolge eingeben:")
            print("  (Enter = gleiche Kommandos wie vorher)")
            command_input = input("Kommandos: ").strip()

            if command_input:
                commands = [cmd.strip().lower() for cmd in command_input.split(',')]
                valid_commands = ['left', 'right', 'straight']
                invalid = [c for c in commands if c not in valid_commands]
                if invalid:
                    print(f"FEHLER: Ungueltige Kommandos: {', '.join(invalid)}")
                    print("Reset abgebrochen.")
                    return
                self.auto_navigator.commands = commands
                self.auto_navigator.command_index = 0
                print(f"Neue Kommandos: {', '.join(commands)}")

            print("\nMaximale Distanz:")
            print("  (Enter = gleiche Distanz wie vorher)")
            max_km_input = input("Stopp nach (km): ").strip()

            if max_km_input:
                try:
                    max_km = float(max_km_input)
                    if max_km <= 0:
                        print("FEHLER: Distanz muss groesser als 0 sein!")
                        print("Reset abgebrochen.")
                        return
                    self.auto_navigator.max_distance_km = max_km
                    print(f"Neue Max. Distanz: {max_km} km")
                except ValueError:
                    print("FEHLER: Ungueltige Zahl!")
                    print("Reset abgebrochen.")
                    return

            # Neuen Navigator initialisieren
            from navigator import Navigator
            self.navigator = Navigator(self.graph)

            # AutoNavigator zurücksetzen
            self.auto_navigator.navigator = self.navigator
            self.auto_navigator.command_index = 0
            self.auto_navigator.dead_end_nodes = []
            self.auto_navigator.temp_blocked_nodes = []
            self.auto_navigator.paused = self.auto_navigator.stepper_mode
            self.auto_navigator.stats = {
                'commands_executed': 0,
                'commands_pending': 0,
                'auto_straight_count': 0,
                'dead_ends_found': 0,
                'fallback_moves': 0,
                'steps_total': 0
            }

            # Karte neu zeichnen
            self.update()

            # Timer neu starten wenn continuous mode
            if not self.auto_navigator.stepper_mode:
                self.start_auto_timer()

            print("-"*60)
            print("Reset abgeschlossen! Navigation neu gestartet.")
            print("-"*60)

        else:
            if config.DEBUG_MODE:
                print(f"   INFO: Unbekannte Taste (ignoriert)")


    def draw_final_stats_overlay(self):
        """
        Zeichnet finale Statistiken als Overlay auf die Karte.

        WIRD AUFGERUFEN wenn Navigation abgeschlossen ist (100%).
        """
        stats = self.auto_navigator.get_auto_stats()

        # Erstelle Statistik-Text
        stats_text = (
            "NAVIGATION ABGESCHLOSSEN!\n"
            "==========================\n"
            f"Strecke: {stats['distance_km']:.2f} km (100%)\n"
            "\n"
            f"Ausgefuehrte Kommandos:  {stats['commands_executed']}\n"
            f"Wartende Kommandos:      {stats['commands_pending']}\n"
            f"Auto-Geradeaus Schritte: {stats['auto_straight']}\n"
            f"Sackgassen gefunden:     {stats['dead_ends']}\n"
            f"Ausweichbewegungen:      {stats['fallback_moves']}\n"
            f"Gesamtschritte:          {stats['steps_total']}\n"
            "\n"
            "R = Reset (neue Konfiguration)\n"
            "Q = Beenden"
        )

        # Zeichne Box in der Mitte der Karte
        self.ax.text(0.5, 0.5, stats_text,
                    transform=self.ax.transAxes,
                    fontsize=11,
                    verticalalignment='center',
                    horizontalalignment='center',
                    bbox=dict(boxstyle='round,pad=1.0',
                            facecolor='white',
                            edgecolor='green',
                            linewidth=3,
                            alpha=0.95),
                    zorder=200,
                    family='monospace')


    def show_final_stats(self):
        """Zeigt finale Statistiken nach Abschluss"""
        print("\n" + "="*60)
        print("NAVIGATION ABGESCHLOSSEN!")
        print("="*60)
        self.auto_navigator.print_stats()

        # Zeichne Statistiken auch auf der Karte
        self.draw_final_stats_overlay()
        self.fig.canvas.draw()


    def run(self):
        """Startet die interaktive Auto-Karte"""
        print("\n" + "="*60)
        print("AUTO-NAVIGATION GESTARTET")
        print("="*60)
        print("Steuerung:")
        print("  SPACE : Naechster Schritt (Stepper-Modus)")
        print("  C     : Continuous Mode (automatisch)")
        print("  P     : Pause / Stepper Mode")
        print("  I     : Informationen anzeigen")
        print("  Q     : Beenden")
        print("="*60 + "\n")

        # Zeichne initiale Karte
        self.update()

        # Starte Timer wenn continuous mode
        if not self.auto_navigator.stepper_mode:
            self.auto_navigator.running = True
            self.start_auto_timer()

        # Zeige Fenster
        plt.show()


# ============================================================================
# TEST-CODE
# ============================================================================

if __name__ == "__main__":
    print("TEST: interactive_map_auto.py")
    print("WARNUNG: Kann nicht alleinstehend getestet werden")
    print("   Benoetigt Graph, Navigator und AutoNavigator")
    print("   Nutze main.py mit Modus 3 oder 4")
