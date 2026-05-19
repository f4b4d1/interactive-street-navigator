"""
HAUPTPROGRAMM
=============
⭐ HIER BEGINNT ALLES! ⭐

Diese Datei ist der Einstiegspunkt des Programms.
Sie koordiniert alle anderen Module:
    1. Lädt die Karte (map_loader.py)
    2. Zeigt die Karte an (visualizer.py)
    3. Nutzt Einstellungen (config.py)

ABHÄNGIGKEITEN:
    main.py → config.py      (liest Einstellungen)
    main.py → map_loader.py  (lädt Kartendaten)
    main.py → visualizer.py  (zeigt Karte an)
"""

import sys
import config
from map_loader import load_map
from visualizer import show_map, save_map
from navigator import Navigator
from interactive_map import InteractiveMap
from auto_navigator import AutoNavigator
from interactive_map_auto import InteractiveMapAuto


def main():
    """
    Die Hauptfunktion - orchestriert das gesamte Programm.

    ABLAUF:
        1. Begrüßung anzeigen
        2. Karte laden
        3. Karte visualisieren
        4. Optional: Karte speichern
        5. Reset-Schleife

    RESET-FUNKTION:
        Nach Beendigung eines Modus kann mit 'R' neu gestartet werden,
        ohne das gesamte Programm zu beenden.
    """

    print("\n" + "="*60)
    print("INTERAKTIVE STRASSENKARTEN-NAVIGATION")
    print("="*60)
    print(f"Stadt: {config.CITY_NAME}")
    print(f"Netzwerk-Typ: {config.NETWORK_TYPE}")
    print("="*60 + "\n")

    # ========================================================================
    # SCHRITT 1: KARTE LADEN
    # ========================================================================

    print("Schritt 1/3: Kartendaten laden...")
    print("-" * 60)

    # Rufe load_map() aus map_loader.py auf
    # Diese Funktion gibt einen networkx-Graph zurück
    graph = load_map()

    # Fehlerbehandlung: Was, wenn die Karte nicht geladen werden konnte?
    if graph is None:
        print("\nFEHLER: Programm wird beendet, da keine Karte geladen werden konnte.")
        print("TIPP: Ueberpruefe die Einstellungen in src/config.py")
        sys.exit(1)  # Programm mit Fehlercode beenden

    print("-" * 60)

    # ========================================================================
    # RESET-SCHLEIFE: Ermöglicht Neustart ohne Programm-Ende
    # ========================================================================

    reset_requested = True  # Startet initial

    while reset_requested:
        reset_requested = False  # Reset zurücksetzen

        # ====================================================================
        # SCHRITT 2: MODUS WÄHLEN
        # ====================================================================

        print("\nSchritt 2/3: Modus waehlen...")
    print("-" * 60)
    print("Welchen Modus möchtest du starten?")
    print("  [1] Statische Karte anzeigen (Phase 1)")
    print("  [2] Interaktive Navigation (Phase 2)")
    print("  [3] Auto-Navigation - Continuous (Phase 3)")
    print("  [4] Auto-Navigation - Stepper (Phase 3 Debug)")
    print("-" * 60)

    # WHILE-SCHLEIFE: Frage so lange, bis gültige Eingabe
    mode = None
    while mode not in ["1", "2", "3", "4"]:
        mode = input("Deine Wahl (1-4): ").strip()

        # Prüfe, ob Eingabe gültig ist
        if mode not in ["1", "2", "3", "4"]:
            print("FEHLER: Bitte nur '1', '2', '3' oder '4' eingeben!")
            print()  # Leerzeile für bessere Lesbarkeit

    # ========================================================================
    # MODUS 1: STATISCHE VISUALISIERUNG
    # ========================================================================

    if mode == "1":
        print("\nSchritt 3/3: Statische Karte wird angezeigt...")
        print("-" * 60)

        # Rufe show_map() aus visualizer.py auf
        # Diese Funktion öffnet ein Fenster mit der Karte
        show_map(graph)

        print("-" * 60)

        # Optional: Karte speichern
        print("\nMoechtest du die Karte als Bild speichern?")
        user_input = input("   Dateiname eingeben (oder Enter zum Überspringen): ").strip()

        if user_input:
            # Stelle sicher, dass die Datei mit .png endet
            if not user_input.endswith('.png'):
                user_input += '.png'

            save_map(graph, filename=user_input)
        else:
            print("   Uebersprungen")

    # ========================================================================
    # MODUS 2: INTERAKTIVE NAVIGATION
    # ========================================================================

    elif mode == "2":
        print("\nSchritt 3/3: Interaktive Navigation wird gestartet...")
        print("-" * 60)

        # Navigator initialisieren
        # Navigator verwaltet die aktuelle Position und Bewegung
        print("Initialisiere Navigator...")
        navigator = Navigator(graph)

        # Zeige Startposition
        start_pos = navigator.get_current_position()
        print(f"Startposition: Knoten {start_pos['node']}")
        print(f"   GPS: {start_pos['coords'][0]:.6f}, {start_pos['coords'][1]:.6f}")

        # Zeige verfügbare Richtungen am Start
        start_directions = navigator.get_available_directions()
        print("\nVerfuegbare Richtungen am Start:")
        for direction, node in start_directions.items():
            if node:
                print(f"   {direction.capitalize():10s}: → Knoten {node}")

        print("-" * 60)

        # Interaktive Karte starten
        # InteractiveMap verbindet Visualisierung mit Navigator
        interactive_map = InteractiveMap(graph, navigator)
        interactive_map.run()

    # ========================================================================
    # MODUS 3 & 4: AUTO-NAVIGATION
    # ========================================================================

    elif mode == "3" or mode == "4":
        stepper_mode = (mode == "4")
        mode_name = "STEPPER (Schritt-fuer-Schritt)" if stepper_mode else "AUTO (kontinuierlich)"

        print(f"\nSchritt 3/3: Auto-Navigation wird konfiguriert ({mode_name})...")
        print("-" * 60)

        # ========================================================================
        # EINGABE: KOMMANDOFOLGE
        # ========================================================================

        print("\nKommandofolge eingeben:")
        print("  Moeglich: left, right, straight")
        print("  Beispiel: left,right,right,left")
        print("  Die Folge wird zirkulaer wiederholt")
        print()

        command_input = input("Kommandos (mit Komma getrennt): ").strip()

        if not command_input:
            print("FEHLER: Keine Kommandos eingegeben!")
            sys.exit(1)

        commands = [cmd.strip().lower() for cmd in command_input.split(',')]

        # Validierung
        valid_commands = ['left', 'right', 'straight']
        for cmd in commands:
            if cmd not in valid_commands:
                print(f"FEHLER: '{cmd}' ist kein gueltiges Kommando!")
                print(f"Erlaubt sind: {', '.join(valid_commands)}")
                sys.exit(1)

        # ========================================================================
        # EINGABE: MAXIMALE DISTANZ
        # ========================================================================

        print("\nMaximale Distanz:")
        print("  Die Navigation stoppt, wenn diese Distanz erreicht ist")
        print("  Beispiel: 5 (fuer 5 km)")
        print()

        max_km_input = input("Stopp nach (km): ").strip()

        if not max_km_input:
            print("FEHLER: Keine Distanz eingegeben!")
            sys.exit(1)

        try:
            max_km = float(max_km_input)
            if max_km <= 0:
                print("FEHLER: Distanz muss groesser als 0 sein!")
                sys.exit(1)
        except ValueError:
            print("FEHLER: Bitte gueltige Zahl eingeben!")
            sys.exit(1)

        # ========================================================================
        # ZUSAMMENFASSUNG
        # ========================================================================

        print("\n" + "="*60)
        print("KONFIGURATION")
        print("="*60)
        print(f"Kommandos: {', '.join(commands)} (zirkulaer)")
        print(f"Max. Distanz: {max_km} km")
        print(f"Modus: {mode_name}")
        print("="*60)

        # ========================================================================
        # INITIALISIERUNG
        # ========================================================================

        print("\nInitialisiere Navigator...")
        navigator = Navigator(graph)

        # Zeige Startposition
        start_pos = navigator.get_current_position()
        print(f"Startposition: Knoten {start_pos['node']}")
        print(f"   GPS: {start_pos['coords'][0]:.6f}, {start_pos['coords'][1]:.6f}")

        # Zeige verfügbare Richtungen am Start
        start_directions = navigator.get_available_directions()
        print("\nVerfuegbare Richtungen am Start:")
        for direction, node in start_directions.items():
            if node:
                print(f"   {direction.capitalize():10s}: -> Knoten {node}")

        print("-" * 60)

        # AutoNavigator erstellen
        print("\nInitialisiere AutoNavigator...")
        auto_nav = AutoNavigator(navigator, commands, max_km, stepper_mode)

        # Interaktive Karte mit Auto-Navigation starten
        interactive_map_auto = InteractiveMapAuto(graph, navigator, auto_nav)
        interactive_map_auto.run()

    # HINWEIS: Der "else"-Fall kann nicht mehr auftreten,
    # da die while-Schleife oben nur gültige Eingaben durchlässt

    # ========================================================================
    # ABSCHLUSS
    # ========================================================================

    print("\n" + "="*60)
    print("Programm erfolgreich beendet!")
    print("="*60)
    print("\nNAECHSTE SCHRITTE:")
    print("   Phase 5: Strassentyp-Filter (Forstwege, Autobahnen)")
    print("   Phase 6: Pathfinding-Algorithmen (Dijkstra, A*)")
    print("   Phase 7: C++ Port")
    print("="*60 + "\n")


# ============================================================================
# PROGRAMM-EINSTIEGSPUNKT
# ============================================================================

# Diese Zeilen stellen sicher, dass main() nur ausgeführt wird,
# wenn diese Datei direkt gestartet wird (nicht wenn sie importiert wird)

if __name__ == "__main__":
    # __name__ ist eine spezielle Variable in Python
    # __name__ == "__main__" bedeutet: Diese Datei wurde direkt ausgeführt
    # (nicht als Modul importiert)

    try:
        main()
    except KeyboardInterrupt:
        # Wenn der Benutzer Ctrl+C drückt
        print("\n\nProgramm durch Benutzer abgebrochen (Ctrl+C)")
        sys.exit(0)
    except Exception as e:
        # Fange alle unerwarteten Fehler ab
        print(f"\n\nUNERWARTETER FEHLER: {e}")
        print("Bitte melde diesen Fehler!")
        sys.exit(1)
