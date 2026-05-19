"""
AUTO NAVIGATOR MODUL
====================
Automatische Navigation mit Kommandofolgen.

HAUPTAUFGABEN:
1. Kommandofolgen ausführen (zirkulär)
2. Intelligentes Kommando-Handling
3. Auto-Geradeaus bei geraden Strecken
4. Sackgassenerkennung und -vermeidung
5. Stepper-Modus für Debugging

ABLAUF:
    1. Hole verfügbare Richtungen (gefiltert)
    2. Prüfe auf Sackgasse
    3. Prüfe auf Auto-Geradeaus
    4. Führe Kommando aus (oder weiche aus)
    5. Wiederhole bis max. Distanz erreicht
"""

import config


class AutoNavigator:
    """
    Klasse für automatische Navigation mit Kommandofolgen.

    FEATURES:
    - Zirkuläre Kommandofolge
    - Intelligentes Ausweichen
    - Sackgassenerkennung
    - Temporäre Knoten-Blockierung
    - Stepper-Modus
    """

    def __init__(self, navigator, commands, max_distance_km, stepper_mode=False):
        """
        Initialisiert den Auto-Navigator.

        PARAMETER:
            navigator: Navigator-Instanz
            commands: Liste von Kommandos ['left', 'right', 'straight']
            max_distance_km: Maximale Distanz in km (Stopp-Bedingung)
            stepper_mode: True = Schritt-für-Schritt, False = Kontinuierlich
        """
        self.navigator = navigator
        self.commands = commands
        self.max_distance_km = max_distance_km
        self.stepper_mode = stepper_mode

        # Aktuelles Kommando (zirkulär)
        self.command_index = 0

        # Status
        self.running = False
        self.paused = stepper_mode  # Im Stepper-Modus startet pausiert

        # Sackgassen
        self.dead_end_nodes = []       # Dauerhaft: Alle gefundenen Sackgassen
        self.temp_blocked_nodes = []   # Temporär: Nur für nächsten Schritt

        # Statistiken
        self.stats = {
            'commands_executed': 0,      # Erfolgreich ausgeführt
            'commands_pending': 0,       # Wie oft mussten wir warten?
            'auto_straight_count': 0,    # Auto-Geradeaus Schritte
            'dead_ends_found': 0,        # Sackgassen gefunden
            'fallback_moves': 0,         # Ausweichbewegungen
            'steps_total': 0             # Gesamtschritte
        }

        if config.DEBUG_MODE:
            print("\nAutoNavigator initialisiert:")
            print(f"   Kommandos: {', '.join(commands)} (zirkulaer)")
            print(f"   Max. Distanz: {max_distance_km} km")
            print(f"   Modus: {'STEPPER' if stepper_mode else 'AUTO'}")


    def get_current_command(self):
        """
        Gibt aktuelles Kommando zurück (zirkulär).

        BEISPIEL:
            commands = ['left', 'right', 'right']
            command_index = 0 → 'left'
            command_index = 3 → 'left' (zirkulär: 3 % 3 = 0)
        """
        return self.commands[self.command_index % len(self.commands)]


    def mark_command_executed(self):
        """Markiert Kommando als ausgeführt → Nächstes"""
        self.command_index += 1
        self.stats['commands_executed'] += 1

        if config.DEBUG_MODE:
            next_cmd = self.get_current_command()
            print(f"   Kommando ausgefuehrt! Naechstes: {next_cmd}")


    def is_finished(self):
        """
        Prüft Stopp-Bedingung: Maximale Distanz erreicht?

        RÜCKGABE:
            True wenn fertig, sonst False
        """
        current_km = self.navigator.total_distance / 1000
        return current_km >= self.max_distance_km


    def get_available_directions_filtered(self):
        """
        Gibt verfügbare Richtungen zurück, OHNE temporär blockierte Knoten.

        ZWECK:
            Nach Sackgasse: Verhindert sofortiges Zurückfahren in die Sackgasse.

        RÜCKGABE:
            dict: {'left': node_id, 'right': None, 'straight': node_id, 'back': node_id}
        """
        all_directions = self.navigator.get_available_directions()

        filtered = {}
        for direction, target_node in all_directions.items():
            # Ist Zielknoten temporär blockiert?
            if target_node in self.temp_blocked_nodes:
                filtered[direction] = None  # Nicht verfügbar
            else:
                filtered[direction] = target_node

        # Debug-Ausgabe
        if config.DEBUG_MODE and len(self.temp_blocked_nodes) > 0:
            print(f"   Temp. blockierte Knoten: {self.temp_blocked_nodes}")
            blocked_dirs = [d for d, n in all_directions.items()
                          if n in self.temp_blocked_nodes]
            if blocked_dirs:
                print(f"   Blockierte Richtungen: {', '.join(blocked_dirs)}")

        return filtered


    def is_dead_end(self, directions):
        """
        Prüft ob Sackgasse: Nur 'back' verfügbar?

        PARAMETER:
            directions: dict von get_available_directions_filtered()

        RÜCKGABE:
            True wenn Sackgasse, sonst False
        """
        available = [d for d, node in directions.items()
                    if node is not None and d != 'back']
        return len(available) == 0


    def should_auto_continue(self, directions):
        """
        Prüft Auto-Geradeaus: Nur 'straight' und 'back' verfügbar?

        ZWECK:
            Keine echte Kreuzung → automatisch weiterfahren ohne Kommando

        PARAMETER:
            directions: dict von get_available_directions_filtered()

        RÜCKGABE:
            True wenn Auto-Geradeaus, sonst False
        """
        available = [d for d, node in directions.items()
                    if node is not None and d != 'back']
        return available == ['straight']


    def handle_dead_end(self):
        """
        Behandelt Sackgasse:
        1. Zurückfahren
        2. Historie bereinigen
        3. Knoten temporär blockieren

        WICHTIG:
            temp_blocked_nodes wird NICHT hier geleert!
            Erst im nächsten step() nach erfolgreicher Bewegung.
        """
        dead_end_node = self.navigator.current_node

        # Markiere als Sackgasse (dauerhaft für Visualisierung)
        if dead_end_node not in self.dead_end_nodes:
            self.dead_end_nodes.append(dead_end_node)
            self.stats['dead_ends_found'] += 1

            if config.DEBUG_MODE:
                print(f"   SACKGASSE gefunden: Knoten {dead_end_node}")

        # Fahre zurück
        success = self.navigator.move('back')

        if success:
            # Entferne Sackgassen-Knoten aus Historie
            removed = self.navigator.remove_last_visited()

            # WICHTIG: Blockiere diesen Knoten temporär
            # (verhindert sofortiges Zurückfahren)
            self.temp_blocked_nodes.append(dead_end_node)

            if config.DEBUG_MODE:
                print(f"   Zurueck gefahren, Knoten {removed} aus Historie entfernt")
                print(f"   Knoten {dead_end_node} temporaer blockiert")


    def step(self):
        """
        Führt EINEN Navigationsschritt aus.

        ABLAUF:
            1. Prüfe Stopp-Bedingung
            2. Prüfe Pause (Stepper-Modus)
            3. Hole gefilterte Richtungen
            4. Sackgasse? → handle_dead_end()
            5. Auto-Geradeaus? → fahre straight
            6. Sonst: Führe Kommando aus (oder weiche aus)
            7. Lösche temp_blocked_nodes

        RÜCKGABE:
            True wenn weiter, False wenn fertig
        """
        self.stats['steps_total'] += 1

        # 1. STOPP-BEDINGUNG
        if self.is_finished():
            self.running = False
            if config.DEBUG_MODE:
                print("\nMax. Distanz erreicht! Navigation beendet.")
            return False

        # 2. STEPPER-MODUS: Pausiert?
        if self.paused and self.stepper_mode:
            return True  # Warte auf Benutzer-Input

        # 3. HOLE GEFILTERTE RICHTUNGEN (ohne temp. blockierte)
        directions = self.get_available_directions_filtered()

        if config.DEBUG_MODE:
            current_cmd = self.get_current_command()
            print(f"\nSchritt {self.stats['steps_total']}: Aktuelles Kommando = {current_cmd}")
            avail = [d for d, n in directions.items() if n is not None and d != 'back']
            print(f"   Verfuegbare Richtungen: {', '.join(avail) if avail else 'nur back'}")

        # 4. SACKGASSE?
        if self.is_dead_end(directions):
            self.handle_dead_end()

            # Stepper: Nach Sackgasse pausieren
            if self.stepper_mode:
                self.paused = True

            # WICHTIG: temp_blocked_nodes NICHT hier clearen!
            # Erst nach erfolgreichem Schritt
            return True

        # 5. AUTO-GERADEAUS?
        if self.should_auto_continue(directions):
            if config.DEBUG_MODE:
                print("   Auto-Geradeaus (keine echte Kreuzung)")

            self.navigator.move('straight')
            self.stats['auto_straight_count'] += 1

            # Blockierung aufheben (erfolgreiche Bewegung)
            self.temp_blocked_nodes.clear()

            # Stepper: Nach Auto-Geradeaus pausieren
            if self.stepper_mode:
                self.paused = True

            return True

        # 6. ECHTE KREUZUNG - KOMMANDO AUSFÜHREN
        current_command = self.get_current_command()

        # Ist gewünschtes Kommando verfügbar?
        if directions[current_command] is not None:
            # JA → Führe aus
            if config.DEBUG_MODE:
                print(f"   Fuehre Kommando aus: {current_command}")

            success = self.navigator.move(current_command)
            if success:
                self.mark_command_executed()

        else:
            # NEIN → AUSWEICHEN
            if config.DEBUG_MODE:
                print(f"   Kommando '{current_command}' nicht verfuegbar, weiche aus")

            # Bevorzuge geradeaus
            if directions['straight'] is not None:
                if config.DEBUG_MODE:
                    print("   Ausweichen: straight")
                self.navigator.move('straight')

            else:
                # Nimm erste verfügbare (außer back)
                moved = False
                for direction in ['left', 'right']:
                    if directions[direction] is not None:
                        if config.DEBUG_MODE:
                            print(f"   Ausweichen: {direction}")
                        self.navigator.move(direction)
                        self.stats['fallback_moves'] += 1
                        moved = True
                        break

                # Notfall: Nur back verfügbar
                if not moved and directions['back'] is not None:
                    if config.DEBUG_MODE:
                        print("   NOTFALL: Nur back verfuegbar")
                    self.navigator.move('back')
                    self.stats['fallback_moves'] += 1

            # Kommando NICHT ausgeführt → bleibt beim gleichen
            self.stats['commands_pending'] += 1

        # 7. BLOCKIERUNG AUFHEBEN (erfolgreiche Bewegung)
        self.temp_blocked_nodes.clear()

        # 8. STEPPER-MODUS: Nach jedem Schritt pausieren
        if self.stepper_mode:
            self.paused = True

        return True


    def resume(self):
        """Fortsetzen (für Stepper-Modus): Hebt Pause auf"""
        self.paused = False


    def toggle_stepper(self):
        """Wechselt zwischen Stepper/Continuous Modus"""
        self.stepper_mode = not self.stepper_mode
        if self.stepper_mode:
            self.paused = True
            if config.DEBUG_MODE:
                print("\nModus: STEPPER (Schritt-fuer-Schritt)")
        else:
            self.paused = False
            if config.DEBUG_MODE:
                print("\nModus: AUTO (kontinuierlich)")


    def get_auto_stats(self):
        """
        Gibt Statistiken für Auto-Navigation zurück.

        RÜCKGABE:
            dict mit allen relevanten Statistiken
        """
        current_km = self.navigator.total_distance / 1000
        progress_percent = (current_km / self.max_distance_km * 100) if self.max_distance_km > 0 else 0

        return {
            'distance_km': current_km,
            'max_distance_km': self.max_distance_km,
            'progress_percent': progress_percent,
            'commands_executed': self.stats['commands_executed'],
            'commands_pending': self.stats['commands_pending'],
            'auto_straight': self.stats['auto_straight_count'],
            'dead_ends': self.stats['dead_ends_found'],
            'fallback_moves': self.stats['fallback_moves'],
            'steps_total': self.stats['steps_total'],
            'current_command': self.get_current_command(),
            'command_index': self.command_index % len(self.commands),
            'is_paused': self.paused,
            'is_stepper': self.stepper_mode
        }


    def print_stats(self):
        """Gibt formatierte Statistiken im Terminal aus"""
        stats = self.get_auto_stats()

        print("\n" + "="*60)
        print("AUTO-NAVIGATION STATISTIK")
        print("="*60)
        print(f"Fortschritt: {stats['distance_km']:.2f} / {stats['max_distance_km']:.1f} km ({stats['progress_percent']:.1f}%)")
        print(f"Aktuelles Kommando: {stats['current_command'].upper()} (Index: {stats['command_index']})")
        print()
        print(f"Ausgefuehrte Kommandos:  {stats['commands_executed']}")
        print(f"Wartende Kommandos:      {stats['commands_pending']}")
        print(f"Auto-Geradeaus Schritte: {stats['auto_straight']}")
        print(f"Sackgassen gefunden:     {stats['dead_ends']}")
        print(f"Ausweichbewegungen:      {stats['fallback_moves']}")
        print(f"Gesamtschritte:          {stats['steps_total']}")
        print()
        print(f"Modus: {'STEPPER' if stats['is_stepper'] else 'AUTO'} {'(PAUSIERT)' if stats['is_paused'] else '(LAEUFT)'}")
        print("="*60 + "\n")


# ============================================================================
# TEST-CODE
# ============================================================================

if __name__ == "__main__":
    print("TEST: auto_navigator.py")
    print("WARNUNG: Kann nicht alleinstehend getestet werden")
    print("   Benoetigt Navigator-Instanz und Graph")
    print("   Nutze main.py mit Modus 3 oder 4")
