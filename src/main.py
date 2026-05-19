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
from main_modes import run_mode_1, run_mode_2, run_mode_3_4


def main():
    """
    Die Hauptfunktion - orchestriert das gesamte Programm.

    ABLAUF:
        1. Begrüßung anzeigen
        2. Karte laden
        3. Modus-Schleife (mit Reset-Funktion)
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

    graph = load_map()

    if graph is None:
        print("\nFEHLER: Programm wird beendet, da keine Karte geladen werden konnte.")
        print("TIPP: Ueberpruefe die Einstellungen in src/config.py")
        sys.exit(1)

    print("-" * 60)

    # ========================================================================
    # RESET-SCHLEIFE: Ermöglicht Neustart ohne Programm-Ende
    # ========================================================================

    reset_requested = True

    while reset_requested:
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

            if mode not in ["1", "2", "3", "4"]:
                print("FEHLER: Bitte nur '1', '2', '3' oder '4' eingeben!")
                print()

        # ====================================================================
        # MODUS AUSFÜHREN
        # ====================================================================

        if mode == "1":
            reset_requested = run_mode_1(graph)

        elif mode == "2":
            reset_requested = run_mode_2(graph)

        elif mode == "3":
            reset_requested = run_mode_3_4(graph, stepper_mode=False)

        elif mode == "4":
            reset_requested = run_mode_3_4(graph, stepper_mode=True)

        # ====================================================================
        # RESET CHECK
        # ====================================================================

        if reset_requested:
            print("\n" + "="*60)
            print("NEUSTART...")
            print("="*60)
        else:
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

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nProgramm durch Benutzer abgebrochen (Ctrl+C)")
        sys.exit(0)
    except Exception as e:
        print(f"\n\nUNERWARTETER FEHLER: {e}")
        print("Bitte melde diesen Fehler!")
        import traceback
        traceback.print_exc()
        sys.exit(1)
