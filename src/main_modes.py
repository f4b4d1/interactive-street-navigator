# Hilfsfunktion: Führt die Modi aus und gibt reset_requested zurück

def run_mode_1(graph):
    """Modus 1: Statische Visualisierung"""
    from visualizer import show_map, save_map

    print("\nSchritt 3/3: Statische Karte wird angezeigt...")
    print("-" * 60)

    show_map(graph)

    print("-" * 60)

    # Optional: Karte speichern
    print("\nMoechtest du die Karte als Bild speichern?")
    user_input = input("   Dateiname eingeben (oder Enter zum Überspringen): ").strip()

    if user_input:
        if not user_input.endswith('.png'):
            user_input += '.png'
        save_map(graph, filename=user_input)
    else:
        print("   Uebersprungen")

    return False  # Kein Reset


def run_mode_2(graph):
    """Modus 2: Interaktive Navigation"""
    from navigator import Navigator
    from interactive_map import InteractiveMap

    print("\nSchritt 3/3: Interaktive Navigation wird gestartet...")
    print("-" * 60)

    print("Initialisiere Navigator...")
    navigator = Navigator(graph)

    start_pos = navigator.get_current_position()
    print(f"Startposition: Knoten {start_pos['node']}")
    print(f"   GPS: {start_pos['coords'][0]:.6f}, {start_pos['coords'][1]:.6f}")

    start_directions = navigator.get_available_directions()
    print("\nVerfuegbare Richtungen am Start:")
    for direction, node in start_directions.items():
        if node:
            print(f"   {direction.capitalize():10s}: -> Knoten {node}")

    print("-" * 60)

    interactive_map = InteractiveMap(graph, navigator)
    return interactive_map.run()  # Gibt reset_requested zurück


def run_mode_3_4(graph, stepper_mode):
    """Modus 3 & 4: Auto-Navigation"""
    import sys
    from navigator import Navigator
    from auto_navigator import AutoNavigator
    from interactive_map_auto import InteractiveMapAuto

    mode_name = "STEPPER (Schritt-fuer-Schritt)" if stepper_mode else "AUTO (kontinuierlich)"

    print(f"\nSchritt 3/3: Auto-Navigation wird konfiguriert ({mode_name})...")
    print("-" * 60)

    # Kommandofolge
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

    valid_commands = ['left', 'right', 'straight']
    for cmd in commands:
        if cmd not in valid_commands:
            print(f"FEHLER: '{cmd}' ist kein gueltiges Kommando!")
            print(f"Erlaubt sind: {', '.join(valid_commands)}")
            sys.exit(1)

    # Maximale Distanz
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

    # Zusammenfassung
    print("\n" + "="*60)
    print("KONFIGURATION")
    print("="*60)
    print(f"Kommandos: {', '.join(commands)} (zirkulaer)")
    print(f"Max. Distanz: {max_km} km")
    print(f"Modus: {mode_name}")
    print("="*60)

    # Initialisierung
    print("\nInitialisiere Navigator...")
    navigator = Navigator(graph)

    start_pos = navigator.get_current_position()
    print(f"Startposition: Knoten {start_pos['node']}")
    print(f"   GPS: {start_pos['coords'][0]:.6f}, {start_pos['coords'][1]:.6f}")

    start_directions = navigator.get_available_directions()
    print("\nVerfuegbare Richtungen am Start:")
    for direction, node in start_directions.items():
        if node:
            print(f"   {direction.capitalize():10s}: -> Knoten {node}")

    print("-" * 60)

    print("\nInitialisiere AutoNavigator...")
    auto_nav = AutoNavigator(navigator, commands, max_km, stepper_mode)

    interactive_map_auto = InteractiveMapAuto(graph, navigator, auto_nav)
    return interactive_map_auto.run()  # Gibt reset_requested zurück
