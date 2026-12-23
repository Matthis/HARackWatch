<img src="custom_components/rackwatch/brand/icon.png" alt="RackWatch-Logo" width="128">

# RackWatch

Zeigt dein Server-Rack als Karte in Home Assistant: Switches, Firewalls, Server mit ihren VMs und USVs, jeweils mit Erreichbarkeit und auf Wunsch mit Stromverbrauch.

- Racks von 4 bis 42 HE, auch mehrere
- Geräte per Drag & Drop verschieben, ausblenden und löschen
- Ping für Geräte und VMs mit den Zuständen online, Pings verloren und offline
- Verbrauch pro Server aus einem vorhandenen Leistungssensor, zum Beispiel von einem Shelly
- Akkustand, Last und Restlaufzeit der USV, zum Beispiel aus der NUT-Integration
- Oberfläche auf Deutsch und Englisch

Benötigt Home Assistant 2026.10 oder neuer.

## Installation

### Über HACS

1. In HACS im Menü **Benutzerdefinierte Repositories** öffnen.
2. `https://github.com/Matthis/HARackWatch` mit dem Typ **Integration** hinzufügen.
3. RackWatch herunterladen und Home Assistant neu starten.

### Von Hand

Kopiere `custom_components/rackwatch` in den Ordner `custom_components` deiner Home-Assistant-Konfiguration und starte Home Assistant neu.

## Einrichtung

1. Unter **Einstellungen > Geräte & Dienste > Integration hinzufügen** nach RackWatch suchen und ein Rack anlegen.
2. Auf der Seite der Integration Switch, Firewall, Server oder USV hinzufügen.
3. Im Dashboard die Karte **RackWatch** hinzufügen. Bei mehreren Racks legst du pro Rack eine Karte an und wählst das Rack in der Karte aus.

HE 1 ist ganz unten. Bei einem Gerät mit mehreren HE gibst du die unterste an.

**VMs** trägst du beim Server ein, eine pro Eintrag: entweder nur den Hostnamen oder `Name = IP-Adresse`. Ohne VMs gilt der Server als Baremetal.

**USV über NUT:** Die NUT-Integration legt den Sensor für die Restlaufzeit deaktiviert an. Aktiviere ihn dort, bevor du ihn auswählst. Eine USV ohne eigene IP-Adresse gilt als online, solange ihre Sensoren Werte liefern.

## Status

| Farbe | Bedeutung mit den Standardwerten |
|---|---|
| Grün | höchstens 1 von 3 Pings verloren |
| Orange | mindestens 2 von 3 Pings verloren |
| Rot | seit 5 Minuten keine Antwort |

Gepingt wird alle 60 Sekunden. Alle Werte änderst du in den Einstellungen des Racks.

Jedes Gerät mit Adresse und jede VM bekommt einen Binärsensor für Automationen. Er ist aus, wenn das Gerät offline ist. Das Attribut `status` enthält `online`, `degraded` oder `offline`.

## Entwicklung

```sh
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python pytest-homeassistant-custom-component home-assistant-frontend icmplib
.venv/bin/python -m pytest
```

Die Versionen müssen zu `package_constraints.txt` der installierten Home-Assistant-Version passen.
