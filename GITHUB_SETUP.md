# GitHub Setup Anleitung

## ✅ Vorbereitung abgeschlossen

Die folgenden Dateien wurden erstellt:
- ✅ `.gitignore` - Verhindert Upload von Cache/temp Dateien
- ✅ `LICENSE` - MIT License
- ✅ `README_GITHUB.md` - Professionelle README für GitHub

## 🚀 Schritte zum Upload auf GitHub

### 1. GitHub Repository erstellen

Gehe zu [github.com/new](https://github.com/new) und:
- **Repository name**: `interactive-street-navigator`
- **Description**: "Interactive map navigation simulator using OpenStreetMap data"
- **Public** oder **Private**: Deine Wahl
- ⚠️ **WICHTIG**: 
  - ❌ KEIN README hinzufügen (haben wir schon)
  - ❌ KEINE .gitignore hinzufügen (haben wir schon)
  - ❌ KEINE License hinzufügen (haben wir schon)

### 2. README umbenennen

```bash
# Sichere die alte README
mv README.md README_LOCAL.md

# Nutze die GitHub-README
mv README_GITHUB.md README.md
```

### 3. Git-Befehle

```bash
# Status prüfen
git status

# Alle Dateien hinzufügen (außer .gitignore Einträge)
git add .

# Commit erstellen
git commit -m "Initial commit: Phase 2 complete with interactive navigation"

# Remote Repository verbinden (ersetze YOUR_USERNAME)
git remote add origin https://github.com/YOUR_USERNAME/interactive-street-navigator.git

# Auf GitHub pushen
git branch -M main
git push -u origin main
```

### 4. Nach dem Upload

Auf GitHub.com:
1. Gehe zu deinem Repository
2. Füge **Topics** hinzu (rechts oben):
   - `python`
   - `openstreetmap`
   - `navigation`
   - `visualization`
   - `interactive`
   - `learning-project`

3. **Optional**: Screenshot erstellen
   - Starte das Programm und mache einen Screenshot
   - Speichere als `screenshot.png`
   - Füge in README.md ein:
     ```markdown
     ## Screenshot
     ![Interactive Navigation](screenshot.png)
     ```

## 📝 Alternative: Nur README ersetzen

Falls du die lokale README behalten willst:

```bash
# Erstelle separate Branch für GitHub-Version
git checkout -b github-readme
mv README_GITHUB.md README.md
git add README.md
git commit -m "Add GitHub README"
git push -u origin github-readme

# Auf GitHub: Setze github-readme als default branch
```

## 🎯 Nach dem Upload

### Repository beschreiben

Auf GitHub, unter "About" (rechts):
- **Description**: "Interactive map navigation simulator using OpenStreetMap data"
- **Website**: (leer lassen oder deine Portfolio-URL)
- **Topics**: python, openstreetmap, navigation, visualization, interactive

### README verbessern

Später kannst du hinzufügen:
- Screenshots
- GIF-Animationen (mit LICEcap oder ScreenToGif)
- Badge für Python-Version
- Badge für License

Beispiel Badges:
```markdown
![Python](https://img.shields.io/badge/python-3.8+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Phase](https://img.shields.io/badge/phase-2%2F5-orange.svg)
```

## ⚠️ Wichtige Hinweise

### Was NICHT hochladen:
- ❌ `data/` Ordner (OpenStreetMap Cache) - ist in .gitignore
- ❌ `__pycache__/` - ist in .gitignore
- ❌ Persönliche Notizen oder ToDo-Listen

### Was hochladen:
- ✅ Alle `.py` Dateien im `src/` Ordner
- ✅ `requirements.txt`
- ✅ `README.md`
- ✅ `LICENSE`
- ✅ `.gitignore`
- ✅ Dokumentation (PHASE2_ERKLAERUNG.md, VERBESSERUNGEN.md, etc.)

## 🔍 Vor dem Push prüfen

```bash
# Zeige, was committed wird
git status

# Zeige Änderungen im Detail
git diff

# Zeige welche Dateien im Commit sind
git diff --cached
```

## 📦 Empfohlene Git-Struktur

```
Commits:
├─ "Initial commit: Phase 2 complete with interactive navigation"
├─ "Add documentation files"
├─ "Optimize zoom inset labels"
└─ "Add MIT License and .gitignore"
```

Oder als ein großer Commit (wie oben).

## 🎓 Git-Tipps für später

### Branches für Features:
```bash
git checkout -b feature/phase-3-automation
# ... Änderungen ...
git commit -m "Implement automatic navigation"
git push -u origin feature/phase-3-automation
```

### Tags für Releases:
```bash
git tag -a v1.0 -m "Phase 2 complete"
git push origin v1.0
```

## ✅ Fertig!

Nach dem Push sollte dein Repository so aussehen:
```
interactive-street-navigator/
├── .gitignore
├── LICENSE
├── README.md (die GitHub-Version)
├── requirements.txt
├── PHASE2_ERKLAERUNG.md
├── VERBESSERUNGEN.md
├── ZOOM_INSET_OPTIMIERUNG.md
└── src/
    ├── main.py
    ├── config.py
    ├── map_loader.py
    ├── navigator.py
    ├── visualizer.py
    └── interactive_map.py
```

Viel Erfolg! 🚀
