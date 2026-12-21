# LibreELEC – Kodi-Hänger erkennen und Netzwerkdienste wieder starten

Wenn Kodi am Fernseher noch ein Bild zeigt, aber keine Eingaben mehr annimmt, helfen zwei getrennte Prüfungen. Antwortet Kodi noch auf lokale Anfragen? Laufen die Dienste, die das Heimnetz verwalten?

Diese Sammlung enthält einen Kodi-Monitor, drei einzeln verwendbare systemd-Ergänzungen und einen optionalen Netzwerkcheck für den Fernseher. Die Beispiele stammen von einem Raspberry Pi 5 mit LibreELEC 12.2.1 und D-Bus 1.15.8. Die öffentliche Fassung verwendet neutrale Dateinamen und enthält keine Originalprotokolle.

## Beobachteter Ausfall

Nach einem Wiedergabeauftrag traten mehrere Zeitüberschreitungen auf. Kodi reagierte stundenlang nicht auf lokale Anfragen. Kurz vor dem Ende des Prozesses protokollierte D-Bus tausende abgewiesene Nachrichten wegen einer vollen Warteschlange beim Kodi-Prozess.

Nach Ablauf der Stoppfrist beendete systemd Kodi zwangsweise. Eine Sekunde später brach der Systembus mit SIGABRT und der Meldung `reply_serial != 0` ab. ConnMan und iwd meldeten den Verlust ihrer Busverbindung und beendeten sich. D-Bus lief wieder an, aber die Netzwerkschnittstellen blieben ohne Heimnetzadresse. ConnMan hatte sich mit Erfolg beendet. Seine Einstellung `Restart=on-failure` griff deshalb nicht. Ein lokaler Start von ConnMan brachte die LAN-Verbindung zurück.

Der Ablauf zeigt, warum sich ein zusätzlicher Wiederanlauf lohnt. Er beweist weder einen Fehler eines bestimmten Kodi-Add-ons noch die Ursache des ersten Hängers.

## Was automatisch passiert

**Kodi-Monitor** – Nach 180 Sekunden Startphase prüft er alle 30 Sekunden über localhost und TCP-Port 9090 erst `JSONRPC.Ping`, dann `GUI.GetProperties`. Beide müssen antworten. Drei fehlerhafte Durchläufe in Folge erzeugen einen Diagnoseeintrag. Das dauert ab Störungsbeginn meist 60 bis 90 Sekunden plus Antwortfrist. Ein Erfolg setzt den Zähler zurück. Die Rückkehr wird einmal protokolliert.

Der Monitor beendet keine Prozesse und startet keine Netzwerkdienste. Ein deaktivierter JSON-RPC-Zugang kann einen Fehlalarm auslösen. Ein eingefrorenes Bild bei funktionierender Schnittstelle kann unentdeckt bleiben. Den Port nicht ins Internet freigeben.

**systemd** – Jeder Dienst hat seine eigene Regel. Die Wartezeiten zählen ab dem jeweiligen Prozessende und werden nicht addiert.

| Dienst | Wann erfolgt ein neuer Startversuch? | Wartezeit |
| --- | --- | --- |
| dbus | Bei einem Fehler | 1 s |
| connman | Auch nach unerwartetem sauberem Ende | 3 s |
| iwd | Auch nach unerwartetem sauberem Ende | 5 s |

Ein explizites `systemctl stop` und reguläres Herunterfahren bleiben wirksam. Die Regeln erkennen keine blockierten, noch laufenden Prozesse. Startlimits und Abhängigkeiten gelten weiterhin. Die Verbindung kann länger brauchen als die Wartezeit.

## Einrichtung

Nur auf Systemen mit den genannten Diensten verwenden. Vor Änderungen einen lokalen Zugriff sicherstellen und vorhandene Regeln prüfen. Bei abweichenden Dienstnamen oder bereits vorhandenen gleichnamigen Dateien zuerst vergleichen. Keine komplette Konfiguration überschreiben.

```sh
systemctl cat dbus.service connman.service iwd.service
systemctl is-active kodi.service
command -v python3
```

Die folgenden Befehle im entpackten Projektverzeichnis auf LibreELEC ausführen. Für den Monitor muss Python unter `/usr/bin/python3` verfügbar sein.

```sh
cp -n kodi-health.py /storage/.config/
cp -n kodi-health.service /storage/.config/system.d/
systemctl daemon-reload
systemctl enable --now kodi-health.service
```

Für den Wiederanlauf nur die benötigten Dienste in der Schleife lassen. Bei absichtlich ausgeschaltetem WLAN kann iwd entfallen.

```sh
for unit in dbus connman iwd; do
  dir="$unit.service.d"
  mkdir -p "/storage/.config/system.d/$dir"
  cp -n "system.d/$dir/90-network-recovery.conf" "/storage/.config/system.d/$dir/"
done
systemctl daemon-reload
systemctl show dbus connman iwd -p Id -p ActiveState -p Restart -p RestartUSec
```

Ein Neustart von D-Bus ist dafür nicht nötig. Bereits gestoppte Dienste starten durch das Einlesen allein nicht.

## Diagnose am Fernseher

Den Ordner `script.networkcheck.local` einschließlich des Ordners selbst als ZIP packen. In Kodi über **Add-ons → Aus ZIP-Datei installieren** installieren und unter **Programm-Add-ons** öffnen. Bei inaktivem ConnMan bietet das Add-on einen lokalen Start nach Bestätigung an. Es benötigt dafür ausreichende Rechte. Es prüft die typischen Schnittstellennamen eth0 und wlan0 und zeigt keine Adressen an.

## Kontrolle und Rückbau

```sh
cat /run/kodi-health
journalctl -u kodi-health.service -n 10 --no-pager
python3 test_health.py
```

Die Datei `/storage/.config/kodi-health.log` entsteht erst bei einem Ereignis. Sie enthält Zeit, Fehlerart, Systemlast, verfügbaren Speicher, freien Swap sowie gegebenenfalls Kodi-Prozessnummer und Kernel-Wartefunktion. Rotation bei 64 KiB mit einer Vorgängerdatei. Vor dem Teilen auch eigene Diagnoseausgaben prüfen.

Zum Rückbau `systemctl disable --now kodi-health.service` ausführen. Nur die selbst hinzugefügten Dateien entfernen und `systemctl daemon-reload` ausführen. Das optionale Add-on lässt sich in Kodi deinstallieren.

Die Tests simulieren Startphase, Fehlerzählung, Erholung und Prozesswechsel. Die ursprüngliche Installation wurde mit laufendem Kodi geprüft. Die öffentliche Fassung wurde nicht auf weiterer Hardware erprobt. Ein Busabsturz wurde nicht künstlich ausgelöst.

[systemd-Dokumentation zu Restart](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#Restart=) · [LibreELEC-Paketstand](https://github.com/LibreELEC/LibreELEC.tv/blob/12.2.1/packages/sysutils/dbus/package.mk)
