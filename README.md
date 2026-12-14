# ScanSnap iX500 → Paperless (Docker)

Ein kleiner Container, der dauerhaft auf die **Scan-Taste des iX500** wartet. Bei jedem Druck scannt er
alle Blätter im Einzug und legt **ein PDF pro Scanvorgang** in den Consume-Ordner von Paperless.
Desktop, XFCE oder VM braucht es dafür nicht. Er baut auf [ScanSnack](https://github.com/elte0/scansnack)
auf (Version v0.6.2, fest eingestellt).

## Dateien

| Datei | Zweck |
|---|---|
| `scan2pdf.py` | wartet auf die Taste, scannt, entfernt leere Seiten und schreibt das PDF |
| `Dockerfile` | Image: Python 3.12 slim + ScanSnack + Skript |
| `docker-compose.yaml` | Container mit allen Einstellungen |
| `tests/test_scan2pdf.py` | Tests ohne Scanner |

## Einrichtung

1. **Alte Lösung beenden.** Der iX500 bedient immer nur einen Rechner. Die ScanSnack-App in der
   Debian-VM muss also beendet sein.
2. **Identität übernehmen (empfohlen).** Kopiere aus der Debian-VM die Datei
   `~/.config/scansnap-bridge/ix500.json` nach `config/scansnap-bridge/ix500.json` neben der
   `docker-compose.yaml`. Dann übernimmt der Container die bestehende Kopplung. Ohne die Datei
   registriert er sich beim ersten Start selbst neu.
3. **`docker-compose.yaml` anpassen:**
   - `SCANNER_IP`: die IP des iX500 (am besten im Router fest vergeben)
   - Consume-Ordner:
     - **Variante A**: Der Ordner liegt auf dem NAS oder ist dort schon eingebunden. Dann trägst du
       den Pfad direkt ein.
     - **Variante B**: Der Ordner ist eine Netzwerkfreigabe (SMB/NFS). Dann bindet Docker die
       Freigabe selbst ein, und am NAS musst du nichts ändern. Den Block dafür findest du
       auskommentiert am Ende der Datei.
4. **Ordner samt `Dockerfile`, `scan2pdf.py` und `docker-compose.yaml` auf das NAS kopieren** und in der
   Docker-App des NAS als Compose-Projekt anlegen. Per SSH geht es auch:

   ```sh
   docker compose up -d --build
   docker compose logs -f
   ```

5. Wenn im Log `Ready: press "Scan" on the scanner.` erscheint: Papier einlegen und die Taste drücken.

## Einstellungen (Umgebungsvariablen)

| Variable | Standard | Bedeutung |
|---|---|---|
| `SCANNER_IP` | – | IP des iX500 (Pflicht) |
| `SCAN_MODE` | `color` | `color` oder `gray` |
| `SCAN_DPI` | `300` | 150, 200, 300 oder 600 |
| `SCAN_DUPLEX` | `true` | beidseitig |
| `SKIP_BLANK` | `true` | leere Seiten weglassen |
| `WHITEN` | `true` | Papierfarbe auf Weiß setzen |
| `CROP` | `true` | auf Papiergröße zuschneiden |
| `FLIP_PAGES` | `false` | Seiten andersherum drehen, falls sie auf dem Kopf stehen (in der Compose-Datei auf `true` gesetzt) |
| `PAGE_SIZE` | `auto` | `auto`, `a4`, `a5`, `letter`, … |
| `POLL_SECONDS` | `5` | wie oft der Papiersensor abgefragt wird. ScanSnack nimmt 0,25 s für die Papieranzeige der App; das kostet dauerhaft etwa 1 % CPU und wird für die Scan-Taste nicht gebraucht |
| `FILENAME_PREFIX` | `scan` | Dateiname wird `scan_2026-12-14_10-30-00.pdf` |
| `SCANNER_PASSWORD` | – | nur nötig, wenn das WLAN-Passwort des Scanners geändert wurde |
| `TZ` | – | Zeitzone für Dateinamen und Log, z. B. `Europe/Berlin` |

## Wichtig

- **`network_mode: host` muss bleiben.** Der Scanner meldet den Tastendruck per UDP an die IP des NAS.
  Im normalen Docker-Netz kommt das nicht im Container an.
- **Paperless sieht nur fertige Dateien.** Das PDF wird erst als `.scan_….pdf.part` geschrieben und
  dann umbenannt. Paperless nimmt also nie eine halbe Datei.
- **Consume-Ordner auf einer Netzwerkfreigabe:** Dort merkt Paperless neue Dateien nicht von selbst
  (inotify funktioniert über SMB/NFS nicht). Setze bei Paperless dann
  `PAPERLESS_CONSUMER_POLLING=10`.
- **Dateirechte:** Die PDFs bekommen die Rechte `0666`, damit Paperless sie nach dem Einlesen löschen
  kann, auch wenn es unter einem anderen Benutzer läuft.
- **Fehler beim Einzug** (Papierstau, Doppeleinzug): Es wird kein PDF geschrieben. Lege die Blätter neu
  ein und drücke die Taste noch einmal.
- **Update von ScanSnack:** `SCANSNACK_REF` im `Dockerfile` erhöhen und danach
  `docker compose up -d --build` ausführen.

## Tests

```sh
pip install "git+https://github.com/elte0/scansnack.git@v0.6.2" pytest
pytest tests
```
