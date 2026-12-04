# Verbesserungsvorschläge für Geopard

Dieser Abschnitt sammelt Punkte, die in den **Quelldaten** (Export aus Geopard bzw. geocat) verbessert werden könnten. Die Pipeline fängt die meisten Punkte ab (siehe Abschnitte 3, 4 und 6). Mit besseren Quelldaten würden aber weniger Sonderregeln, Fallbacks und Warnungen nötig.

Grundlage sind die zwei Beispieldateien `EMGEZHRD_DS.xml` und `BIENSTAO_DS_formatiert.xml`. Die Vorschläge sind **nicht** darauf geprüft, ob sie sich in Geopard konfigurieren lassen.

## Technische Korrekturen am Export

| Nr. | Thema | Befund in den Beispielen | Vorschlag | Wirkung auf die Pipeline |
|---|---|---|---|---|
| 1 | Doppelpunkt in `@codeList` | Bei `cit:CI_RoleCode` fehlt der Doppelpunkt (`http//standards.iso.org/…`). Betroffen sind `mdb:contact`, der Owner und der Distributor (3 von 4 Vorkommen). Der Publisher ist korrekt | `http://` schreiben | Die Pipeline ergänzt den Doppelpunkt (Abschnitt 3.4). Mit korrektem Export entfällt die Normalisierung |
| 2 | Veraltete ISO-19139-Listen | `MD_MaintenanceFrequencyCode`, `MD_RestrictionCode`, `CI_PresentationFormCode` und `MD_KeywordTypeCode` verweisen auf 19139-Listen (Tabelle in 9.3) | Verweis auf die ISO-19115-Liste setzen, wie sie in denselben Dateien bei anderen Codelisten steht: `http://standards.iso.org/iso/19115/resources/Codelists/cat/codelists.xml#<Elementname>` | Keine. Es wird nur `@codeListValue` gelesen |
| 3 | Sprachcodes (ISO 639) | `lan:LanguageCode` verwendet ISO 639-2 mit Verweis auf `http://www.loc.gov/standards/iso639-2/`, z. B. `ger`. Die EU-Sprachliste verwendet andere Codes (`DEU`) | Prüfen, ob ein Code aus einer anderen ISO-639-Variante ausgegeben werden kann, der direkt der EU-Liste entspricht. Falls nicht, ist die Tabelle `language_mapping.csv` weiterhin nötig. Das ist kein Fehler im Export und daher eine Option, keine Pflicht | Die Zuordnung `ger` zu `DEU` ist in `language_mapping.csv` abgedeckt |
| 4 | Dateiformat der Metadaten | In `EMGEZHRD_DS.xml` waren am 2026-11-24 drei Tags falsch benannt (Zeilen 92, 328, 899). Das waren Fehler in der Beispieldatei, nicht im Export | Bei neuen Exports die Wohlgeformtheit mit einem XML-Parser prüfen | Die Pipeline bricht bei nicht wohlgeformtem XML ab |

## Inhaltliche Lücken, die DCAT-Felder betreffen

| Nr. | DCAT-Feld | Befund in den Beispielen | Vorschlag |
|---|---|---|---|
| 5 | `dct:language` | Es gibt keine Ressourcensprache. Nur `mdb:defaultLocale` (Sprache der Metadaten) ist vorhanden und dient als Ersatz | Die Sprache der Daten in `mri:defaultLocale` bzw. `mri:otherLocale` der Identifikation ausgeben |
| 6 | `dct:license` | `mco:otherConstraints` enthält «ZBS-GeoIV». Die Lizenz steht als Freitext in `mco:MD_Constraints/mco:useLimitation` («Freie Nutzung. Quellenangabe ist Pflicht.») | Die Nutzungsbedingung strukturiert angeben (z. B. als Code oder URI in `mco:otherConstraints`), damit sie ohne Textabgleich lesbar ist |
| 7 | `dct:modified`, `dct:issued` | Im Zitat des Datensatzes gibt es nur `creation`. Es gibt weder `publication` noch `revision`. Das Datum der letzten Datenänderung fehlt | Auf Ebene des Datensatzes ein `revision`- und ein `publication`-Datum im `cit:CI_Citation` ausgeben. Dann entfällt der Umweg über `cat:versionDate` |
| 8 | `dct:identifier` | Die ID des Datensatzes (z. B. `EMGEZHRD_DS`) steht nur in `cit:alternateTitle`, der Titel-Variante. Die UUID der Metadaten (`mdb:metadataIdentifier`) ändert sich mit neuen Versionen | Die ID des Datensatzes als `cit:identifier` im Zitat ausgeben. Die Pipeline liest bis dahin `cit:alternateTitle` |
| 9 | `dcat:contactPoint` | `mdb:contact` enthält eine Person der Dienststelle Raum und Wirtschaft (persönliche E-Mail). Der Owner hat eine Funktionsadresse (`lawa@lu.ch`) | Für Kontaktstellen konsequent Funktionsadressen verwenden. Die Rollen (Owner, Publisher, fachlicher Kontakt) eindeutig und vollständig angeben |
| 10 | `dcat:landingPage` | Es gibt keinen Link mit Protokoll `WWW:LINK`. Die Shop-URL dient als Ersatz | Einen Link mit Protokoll `WWW:LINK` zur Produktseite ausgeben |
| 11 | `dct:spatial` | Nur der Text «Kanton Luzern» und eine Bounding Box | Zusätzlich eine geografische Kennung ausgeben (`gex:EX_GeographicDescription` mit Identifikator, z. B. BFS-Nummer), damit die IRI nicht über einen Freitext zugeordnet werden muss |
| 12 | Referenzsystem | `EPSG:2056` steht als Text in `mcc:code` | `mcc:codeSpace` (`EPSG`) und `mcc:code` (`2056`) getrennt ausgeben. Das erleichtert die Bildung der URI für `dct:conformsTo` |
| 13 | Mehrsprachigkeit | Alle Texte nur auf Deutsch (`#DE`) | Titel, Beschreibung und Schlagwörter auch in FR, IT und EN pflegen, soweit verfügbar. DCAT-AP CH sieht mehrsprachige Felder vor |
| 14 | Schlagwort `opendata.swiss` | Das Schlagwort steht in BIENSTAO_DS und fehlt in EMGEZHRD_DS | Einheitlich handhaben. Falls es die Veröffentlichung auf opendata.swiss kennzeichnet, sollte es in allen betroffenen Datensätzen stehen |
| 19 | `dct:description` | Geopard teilt die Beschreibung auf zwei Felder auf: `mri:abstract` und `mri:purpose`. In allen acht Beispieldateien kommen beide vor, `mri:purpose` enthält z. B. Angaben zu Datengrundlage, Auswertungsmethodik und Datenlieferant | Die gesamte Beschreibung in `mri:abstract` führen. `mri:purpose` ist laut ISO 19115 für den Zweck der Daten gedacht (wozu wurden sie erhoben), nicht für den zweiten Teil der Beschreibung. Bis dahin hängt die Pipeline `mri:purpose` an `mri:abstract` an (siehe 4.1) |

## Distribution

| Nr. | DCAT-Feld | Befund in den Beispielen | Vorschlag |
|---|---|---|---|
| 15 | `dcat:accessURL`, `dcat:downloadURL` | Es gibt nur einen Link zur Shop-Seite (`WWW:DOWNLOAD-APP`). Er ist kein direkter Download. Die drei Formate (gdb, shp, gpkg) sind keinem Link zugeordnet | Pro Format eine eigene Online-Ressource mit direktem Download-Link ausgeben, mit eindeutigem Protokoll. Dann kann die Pipeline pro Format eine Distribution erzeugen |
| 16 | `dct:format` | Die Formate sind Freitext («ESRI Shapefile (.shp)») mit leerer Version (`cit:edition`). Dateityp-Code oder Media Type fehlen (Media Type wird nicht gemappt) | Formatnamen vereinheitlichen. Falls möglich einen Dateityp-Code angeben |
| 17 | `dcat:byteSize`, `dct:modified` | Keine Angaben zu Grösse und Änderungsdatum der Distribution | Falls verfügbar ausgeben |
| 18 | `dct:issued` der Distribution | Keine Quelle. Als Ersatz dient `cat:versionDate` | Siehe Nr. 7 |

## Weitere Hinweise

- `cat:versionDate` entspricht in beiden Beispielen dem Revisionsdatum der Metadaten. Wenn das Datum der letzten Datenänderung ausgegeben wird (Nr. 7), kann diese Annahme entfallen.
- Die Vorschläge Nr. 1 und 2 sind rein technisch und haben keinen Einfluss auf das Ergebnis. Die Vorschläge Nr. 5 bis 8 und 15 würden die Qualität der DCAT-Ausgabe am meisten verbessern, weil sie heute durch Fallbacks oder gar nicht abgedeckt sind.