# ScanSnap iX500 → Paperless (Docker)

Ein kleiner Docker-Container, der einen **Fujitsu/PFU ScanSnap iX500** über WLAN direkt an
[Paperless-ngx](https://docs.paperless-ngx.com/) anbindet – ohne ScanSnap Home, ohne Desktop-PC.

Du legst Papier ein und drückst die **Scan-Taste am Scanner**. Der Container scannt alle Blätter im Einzug
und legt daraus **ein PDF** in den Consume-Ordner von Paperless. Paperless liest es von dort automatisch
ein.

Grundlage ist [ScanSnack](https://github.com/elte0/scansnack), ein freier Client für das WLAN-Protokoll der
ScanSnap-Scanner. Dieses Repo verpackt ihn in einen Container, der dauerhaft auf dem NAS oder einem
kleinen Server laufen kann (CPU im Leerlauf unter 0,1 %, RAM ca. 12 MiB). Eine Kopie von ScanSnack liegt
im Repo (`vendor/scansnack`), damit sich der Container auch dann noch bauen lässt, wenn das Original
einmal nicht mehr erreichbar ist.

## Inhalt

- [Funktionen](#funktionen)
- [Voraussetzungen](#voraussetzungen)
- [Installation](#installation)
- [Einstellungen](#einstellungen)
- [Consume-Ordner einbinden](#consume-ordner-einbinden)
- [Aktualisieren](#aktualisieren)
- [Fehlerbehebung](#fehlerbehebung)
- [So funktioniert es](#so-funktioniert-es)
- [Entwicklung](#entwicklung)
- [Lizenz und Hinweise](#lizenz-und-hinweise)

## Funktionen

- Scannen per Knopfdruck am Scanner, ein PDF pro Scanvorgang
- beidseitig oder einseitig, Farbe oder Graustufen, 150–600 dpi
- leere Seiten werden entfernt, Seiten auf Papiergröße zugeschnitten, Papierfarbe auf Weiß gesetzt
- PDFs werden so geschrieben, dass Paperless nie eine halbe Datei einliest
- verbindet sich selbst wieder, wenn der Scanner aus- und eingeschaltet wird
- alle Einstellungen über Umgebungsvariablen, also auch in NAS-Oberflächen ohne Kommandozeile

## Voraussetzungen

- **ScanSnap iX500** im WLAN. Andere Modelle werden von diesem Container nicht unterstützt.
- Ein **Linux-Rechner mit Docker** und Docker Compose im selben Netz wie der Scanner, z. B. ein NAS
  (Synology, UGREEN, QNAP, Unraid, TrueNAS, OpenMediaVault …) oder ein Raspberry Pi.
  Docker Desktop unter Windows oder macOS ist nicht getestet: Dort funktioniert das Host-Netzwerk, über
  das der Scanner den Tastendruck meldet, nur eingeschränkt.
- Eine laufende **Paperless-ngx**-Instanz und Schreibzugriff auf ihren **Consume-Ordner**.
- **Einmalig** ein Windows- oder Mac-Rechner mit ScanSnap Home und USB-Kabel, um den Scanner ins WLAN
  zu bringen (siehe Schritt 1). Ist der Scanner schon im WLAN eingerichtet, entfällt das.

## Installation

### 1. Scanner ins WLAN bringen (einmalig)

Der iX500 lässt sich nur über **ScanSnap Home per USB** ins WLAN einrichten. Dabei trägt er den Rechner
auch in seine Liste bekannter Geräte ein. Der Container übernimmt diese Kopplung beim ersten Start
automatisch.

1. ScanSnap Home auf einem Windows- oder Mac-Rechner installieren und den Scanner per USB anschließen.
2. In ScanSnap Home die WLAN-Verbindung des Scanners einrichten.
3. ScanSnap Home danach **beenden**. Der Scanner nimmt immer nur ein Programm gleichzeitig an.

Gib dem Scanner im Router eine **feste IP-Adresse** (DHCP-Reservierung). Der Container findet ihn
über diese Adresse.

### 2. Dateien auf den Docker-Rechner holen

Per SSH auf dem NAS bzw. Server, z. B. im Docker-Ordner:

```sh
cd /volume1/docker          # Pfad an dein System anpassen
git clone https://github.com/SkipXS/scansnack_docker.git
cd scansnack_docker
```

Ohne Git: Auf GitHub über **Code → Download ZIP** herunterladen und den Ordner auf den Rechner kopieren.

### 3. `docker-compose.yaml` anpassen

Öffne `docker-compose.yaml` und ändere mindestens zwei Stellen:

- **`SCANNER_IP`**: die feste IP des Scanners aus Schritt 1
- **Consume-Ordner**: Ersetze `/pfad/zum/paperless/consume` durch den Pfad zum Consume-Ordner von
  Paperless auf diesem Rechner. Liegt der Ordner auf einem anderen Gerät, siehe
  [Consume-Ordner einbinden](#consume-ordner-einbinden).

Die übrigen Einstellungen kannst du erst einmal so lassen. Alle Optionen stehen unter
[Einstellungen](#einstellungen).

### 4. Container starten

**Per SSH:**

```sh
docker compose up -d --build
```

**In der Docker-Oberfläche des NAS:** Ein neues *Projekt* (Compose-Projekt bzw. *Stack*) anlegen, den Ordner
aus Schritt 2 als Projektordner wählen und die vorhandene `docker-compose.yaml` verwenden. Wichtig ist,
dass das Image **gebaut** wird (*Build*), denn es gibt kein fertiges Image auf Docker Hub.

Beim ersten Start wird das Image gebaut. Das dauert ein bis zwei Minuten.

### 5. Prüfen und erster Scan

Schau ins Log:

```sh
docker compose logs -f
```

Nach einigen Sekunden sollte dort stehen:

```text
2026-12-14 09:53:24 Scanner 192.168.1.50: color, 300 dpi, duplex, … → /consume
2026-12-14 09:53:26 Ready: press "Scan" on the scanner.
```

Leg ein paar Blätter ein und drück die Scan-Taste. Im Log erscheint z. B.
`3 page(s) → /consume/scan_2026-12-14_10-30-00.pdf`, und kurz danach taucht das Dokument in Paperless auf.

**Stehen die Seiten auf dem Kopf?** Dann stell `FLIP_PAGES` um (`true` ↔ `false`) und starte den
Container neu (`docker compose up -d`).

## Einstellungen

Alle Einstellungen stehen unter `environment:` in der `docker-compose.yaml`. Nach einer Änderung:
`docker compose up -d`.

| Variable | Standard | Bedeutung |
|---|---|---|
| `SCANNER_IP` | – | IP-Adresse des iX500 (**Pflicht**) |
| `SCAN_MODE` | `color` | `color` (Farbe) oder `gray` (Graustufen) |
| `SCAN_DPI` | `300` | Auflösung: `150`, `200`, `300` oder `600` |
| `SCAN_DUPLEX` | `true` | beidseitig scannen |
| `SKIP_BLANK` | `true` | leere Seiten weglassen |
| `WHITEN` | `true` | Papierfarbe auf Weiß setzen (gut für leicht graues oder vergilbtes Papier) |
| `CROP` | `true` | jede Seite auf die Papiergröße zuschneiden |
| `FLIP_PAGES` | `false` | Seiten um 180° gedreht ausgeben. In der mitgelieferten `docker-compose.yaml` auf `true`, weil die Seiten im Test sonst auf dem Kopf standen |
| `PAGE_SIZE` | `auto` | Papierformat: `auto`, `a4`, `a5`, `b5`, `letter`, `legal` … |
| `FILENAME_PREFIX` | `scan` | Anfang des Dateinamens, z. B. `scan_2026-12-14_10-30-00.pdf` |
| `SCANNER_PASSWORD` | – | WLAN-Passwort des Scanners. Nur nötig, wenn es geändert wurde; ab Werk sind es die letzten vier Ziffern der Seriennummer |
| `POLL_SECONDS` | `5` | wie oft der Papiersensor abgefragt wird. Für die Scan-Taste unwichtig; kleinere Werte kosten nur CPU |
| `TZ` | – | Zeitzone für Dateinamen und Log, z. B. `Europe/Berlin` |

## Consume-Ordner einbinden

**Variante A – der Ordner ist auf diesem Rechner erreichbar.** Paperless läuft auf demselben Rechner,
oder das System hat die Freigabe schon eingebunden. Dann den Pfad direkt eintragen:

```yaml
    volumes:
      - ./config:/config
      - /volume1/docker/paperless/consume:/consume
```

**Variante B – der Ordner ist eine Netzwerkfreigabe (SMB oder NFS).** Docker kann die Freigabe selbst
einbinden, am System musst du dann nichts ändern. In der `docker-compose.yaml` die Zeile von Variante A
entfernen, `- consume:/consume` einkommentieren und den `volumes:`-Block am Ende der Datei aktivieren:

```yaml
volumes:
  consume:
    driver: local
    driver_opts:
      type: cifs
      device: "//192.168.1.20/consume"
      o: "username=paperless,password=geheim,vers=3.0,file_mode=0666,dir_mode=0777"
```

Für NFS stehen die passenden Zeilen auskommentiert daneben.

**Wichtig bei Netzwerkfreigaben:** Paperless bemerkt neue Dateien auf SMB/NFS nicht von selbst. Setze in
der Konfiguration von **Paperless** `PAPERLESS_CONSUMER_POLLING=10`. Dann schaut es alle 10 Sekunden
nach.

## Aktualisieren

```sh
cd /volume1/docker/scansnack_docker
git stash          # eigene Änderungen an docker-compose.yaml zur Seite legen
git pull
git stash pop      # und wieder anwenden
docker compose up -d --build
```

### Neue ScanSnack-Version übernehmen

ScanSnack liegt als Kopie in `vendor/scansnack`. Welche Version das ist, steht in
`vendor/scansnack/VERSION`. Die Dateien dort nicht von Hand ändern, sondern mit dem Skript ersetzen
(braucht Bash und Git, unter Windows z. B. Git Bash):

```sh
tools/update_scansnack.sh v0.7.0     # gewünschten Tag von ScanSnack angeben
git diff --stat vendor/              # was hat sich geändert?
pytest tests                         # Tests laufen lassen (siehe Entwicklung)
git commit -am "Update ScanSnack to v0.7.0"
```

Lies vorher das [Changelog von ScanSnack](https://github.com/elte0/scansnack/blob/main/CHANGELOG.md).
`scan2pdf.py` nutzt auch interne Teile von ScanSnack (z. B. das Intervall der Papierabfrage). Prüfe nach
einem Update deshalb einen echten Scan und die CPU-Last (`docker stats --no-stream scansnack`).

## Fehlerbehebung

| Problem | Lösung |
|---|---|
| Log: `Scanner not reachable: …` | Normal, wenn der Scanner aus ist oder sich nach einiger Zeit selbst abgeschaltet hat. Der Container versucht es alle 30 s weiter, schreibt das aber nur einmal ins Log. Sobald der Scanner wieder da ist, erscheint `Scanner reachable again.` Kommt diese Meldung bei eingeschaltetem Scanner nicht: Ist er im WLAN? Stimmt `SCANNER_IP`? |
| `Ready` steht im Log, aber die Scan-Taste bewirkt nichts | `network_mode: host` muss in der `docker-compose.yaml` stehen. Eine Firewall auf dem Rechner muss UDP von der Scanner-IP auf den Ports 55265 und 53220 durchlassen. |
| Log: `UDP 55265 not available` | Ein anderes Programm auf dem Rechner belegt den Port, z. B. eine zweite Instanz dieses Containers oder ScanSnap Home. |
| Fehler bei der Registrierung oder zum Passwort | Wurde das WLAN-Passwort des Scanners geändert, trage es als `SCANNER_PASSWORD` ein. |
| Scanner ist bereits belegt | Der Scanner nimmt nur ein Programm gleichzeitig an. ScanSnap Home bzw. die ScanSnack-App auf anderen Rechnern beenden. |
| Seiten stehen auf dem Kopf | `FLIP_PAGES` umstellen. |
| Log: `No paper in the feeder.` | Papier richtig einlegen, Scanner wach? Dann erneut drücken. |
| Log: `Feed error: …` (Papierstau, Doppeleinzug) | Es wurde kein PDF geschrieben. Papierweg freimachen, Blätter neu einlegen, erneut drücken. |
| Seiten mit wenig Inhalt fehlen im PDF | Die Erkennung leerer Seiten war zu streng: `SKIP_BLANK: "false"` setzen. |
| PDF liegt im Consume-Ordner, Paperless liest es nicht ein | Bei Netzwerkfreigaben `PAPERLESS_CONSUMER_POLLING` setzen (siehe oben). Im Log von Paperless nachsehen. |
| Seiten falsch zugeschnitten | `CROP: "false"` setzen. Sehr dunkles Papier wird nie zugeschnitten. |

Der Container schreibt alles, was passiert, mit Uhrzeit ins Log (`docker compose logs -f`). Das Log ist in
der `docker-compose.yaml` auf 3 Dateien zu je 1 MB begrenzt.

## So funktioniert es

1. Der Container meldet sich beim Scanner an (wie ScanSnap Home) und hält die Verbindung.
2. Ein Druck auf die Scan-Taste schickt der Scanner per UDP an die IP des Rechners. Deshalb braucht der
   Container das Host-Netzwerk.
3. Der Container scannt alle Blätter, schneidet und dreht die Seiten, entfernt leere Seiten und bettet
   die JPEG-Bilder direkt in ein PDF ein. Beim Zusammensetzen wird nichts erneut komprimiert.
4. Das PDF wird zuerst als versteckte Datei `.scan_….pdf.part` geschrieben und dann umbenannt. Paperless
   sieht so nur fertige Dateien. Die PDFs bekommen die Rechte `0666`, damit Paperless sie nach dem
   Einlesen löschen kann, auch wenn es unter einem anderen Benutzer läuft.

Die Kopplung mit dem Scanner (Host-ID, MAC) speichert der Container in
`config/scansnap-bridge/ix500.json`. Dieser Ordner muss erhalten bleiben, sonst meldet sich der Container
nach jedem Neubau als neues Gerät an. Er enthält Gerätedaten und ist deshalb von Git ausgeschlossen.

Hast du ScanSnack schon auf einem anderen Rechner benutzt, kannst du dessen
`~/.config/scansnap-bridge/ix500.json` nach `config/scansnap-bridge/` kopieren. Nötig ist das nicht.

## Entwicklung

| Datei | Zweck |
|---|---|
| `scan2pdf.py` | wartet auf die Taste, scannt, entfernt leere Seiten und schreibt das PDF |
| `Dockerfile` | Image: Python 3.12 slim + ScanSnack + Skript |
| `docker-compose.yaml` | Container mit allen Einstellungen |
| `vendor/scansnack/` | unveränderte Kopie von ScanSnack (Version in `VERSION`) |
| `tools/update_scansnack.sh` | ersetzt `vendor/scansnack` durch eine andere ScanSnack-Version |
| `tests/test_scan2pdf.py` | Tests ohne Scanner |

Tests ausführen:

```sh
pip install ./vendor/scansnack pytest
pytest tests
```

## Lizenz und Hinweise

MIT, siehe [LICENSE](LICENSE). ScanSnack stammt von [elte0/scansnack](https://github.com/elte0/scansnack)
und steht ebenfalls unter der MIT-Lizenz; die Kopie in `vendor/scansnack` enthält deren Lizenztext
([vendor/scansnack/LICENSE](vendor/scansnack/LICENSE)).

Inoffizielles Projekt, nicht verbunden mit PFU oder Fujitsu. ScanSnap ist eine Marke der PFU Limited. Das
WLAN-Protokoll wurde von ScanSnack für die Interoperabilität nachgebaut. Nutzung auf eigenes Risiko.
