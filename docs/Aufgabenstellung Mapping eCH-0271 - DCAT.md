## Was wir bauen

Geplant ist eine Python-Mapping Pipeline, mit der Metadaten aus dem eCH-0271-Standard in den DCAT-Standard gemapped werden.
Die Pipeline soll sowohl als Modul verwendet werden können, z.B. mit Airflow, als auch als CLI-Tool.

### Eingabeformat
- XML der Metadaten im eCH-0271-Standard

### Ausgabeformat
- JSONLD [default, mandatory]
- TTL [optional] (Turtle)
- RDF/XML [optional] 

JSONLD soll in jedem Fall ausgegeben werden, TTL und RDF sollen über Flag bei Methodenaufruf im package und im CLI angegeben werden können.

## Hilfestellung

In `field_mappings.xlsx` habe ich zusammengestellt, welche Felder im DCAT-Standard (Spalte DCAT-URI) welchen Feldern im eCH-0271-Standard (Spalte ISO 19115-3 Xpath (eCH-0271)) entsprechen. Hinweise zu den zu verwendenden Codelisten sind in der Spalte (CodeLists). Die Spalte `Verpflichtungsgrad` gibt an, ob ein Feld mandatory, conditional oder optional ist. Felder können auch deprecated sein, diese können ignoriert werden.

## Wie soll gemapped werden

Alle in den Eingangs-Metadaten im eCH-0271-Standard verfügbaren Felder sollen in DCAT übertragen werden. Sowohl für die `Class` `dct:Dataset` wie für `dct:Distribution` . Es soll nur ein Output-File geschrieben werden

Wo immer möglich sollen die Codelists verwendet werden, wie sie offiziell vom Standard vorgeschrieben sind.

### Licence
`dct:license`: Die Lizenz ist in den eCH-Metadaten nicht im Feld `//mdb:identificationInfo//mri:resourceConstraints//mco:MD_LegalConstraints//mco:otherConstraints` angegeben (dort steht nur «ZBS-GeoIV», das Element heisst zudem `che:CHE_MD_LegalConstraints`). Verwendet wird stattdessen `mco:MD_Constraints/mco:useLimitation`. Der Text wird über `mappings/license_mapping.csv` auf eine URI gemäss https://dcat-ap.ch/vocabulary/licenses/20240716.html abgebildet. Fallback, falls kein passender Text vorhanden ist: «Freie Nutzung. Quellenangabe ist Pflicht.» (`https://opendata.swiss/terms-of-use#terms_by`). Details siehe `Dokumentation Mapping eCH-0271 - DCAT.md`.

### dct:identifier

`dct:identifier` ist wie folgt aufgebaut: `[Source-Dataset-ID]`@`[Source-Organisation-ID]` 
Verwende für `[Source-Dataset-ID]` den Eintrag im Feld `//mdb:metadataIdentifier/mcc:MD_Identifier/mcc:code/gco:CharacterString` . Als `[Source-Organisation-ID]` soll zuerst eine Tabelle erstellt werden, die den Slug basierend auf der E-Mail-Adresse (`cit:electronicMailAddress`) im Feld `//mdb:identificationInfo//mri:pointOfContact[.//cit:CI_RoleCode/@codeListValue = "owner"]//che:CHE_CI_Organisation/cit:name/gco:CharacterString` ausliest. Diese Tabelle liegt (vorläufig) in `mappings/organisation_slugs.csv` und wird beim Build ins Package übernommen. Ausgefüllt wird sie manuell. Die Tabelle hat die Spalten: Organisation, E-Mail, Slug.

## Anforderungen
- rdflib
- weitere etablierte Python-Libraries für JSON und XML
- package-Verwaltung mit uv

## Erwartung von Build
- vollständige Pipeline, die als CLI-Tool oder als Python-Modul geladen werden kann
- Tests der Pipeline
- einfaches Airflow-Beispiel, wie Modul in einem DAG verwendet werden kann
- README.md zur Verwendung

## Beispieldaten
- Metadaten-XML-Files im eCH-0271-Standard: `./metadata/ech0271`

## Hintergrund

Dokumentationen zu den Standards sind hier:

- DCAT: https://dcat-ap.ch/releases/v3/3.0.0.html
- eCH: https://www.ech.ch/sites/default/files/imce/eCH-Dossier/eCH-Dossier_PDF_Publikationen/Hauptdokument/STAN_d_REP_2025-01-21_eCH-0271_V1.0.0_Profil%20f%C3%BCr%20Geometadaten.pdf -> insbesondere im Anhang J ist eine Mapping-Table
- Veraltete Doku zum field mapping (DCAT-AP CH v2): https://handbook.opendata.swiss/de/content/glossar/bibliothek/dcat-ap-ch.html

## Limitierungen
- keine commits in ein repo ohne zu fragen
- Stelle bei Unklarheiten zuerst Rückfragen an mich nach und nenne jeweils Beispiele aus den Beispiel-Metadaten, wenn diese dabei helfen, die Frage zu klären.


## Ergänzungen

1. Falsche oder zu breite XPaths in der Tabelle.
- Lizenz: mco:MD_LegalConstraints existiert nicht, das Element heisst che:CHE_MD_LegalConstraints. Dahinter steht nur «ZBS-GeoIV». Der Text «Freie Nutzung. Quellenangabe ist Pflicht.» steht in mco:MD_Constraints/useLimitation.
-> baue das Script so, dass der Wert aus dem Feld "mco:MD_Constraints/useLimitation" verwendet wird, falls er vorhanden ist. Als Fallback, falls dieses Feld nicht exisistiert, soll als default-Wert «Freie Nutzung. Quellenangabe ist Pflicht.» verwendet werden.
Die Zuordnung ist wie folgt gemäss https://dcat-ap.ch/vocabulary/licenses/20240716.html: 

"Freie Nutzung" -> https://opendata.swiss/terms-of-use#terms_open
"Freie Nutzung. Quellenangabe ist Pflicht." -> https://opendata.swiss/terms-of-use#terms_by
"Freie Nutzung. Kommerzielle Nutzung nur mit Bewilligung des Datenlieferanten zulässig." -> https://opendata.swiss/terms-of-use#terms_ask
"Freie Nutzung. Quellenangabe ist Pflicht. Kommerzielle Nutzung nur mit Bewilligung des Datenlieferanten zulässig." -> https://opendata.swiss/terms-of-use#terms_by_ask

Erstelle dazu eine Mapping-Tabelle und lege sie in ein Ordnerverzeichnis mit Mappings ab für die spätere Verwendung in der Pipeline. Verwende ein maschinenlesbares Format welches am sinnvollsten ist. Muss nicht menschenlesbar sein
- dokumentiere diese Zuordnung sauber in der Dokumentation

- Format: distributionFormat ist Geschwister von transferOptions, nicht darunter. Die Treffer sind ESRI Geodatabase (.gdb), ESRI Shapefile (.shp) und OGC GeoPackage (.gpkg).
-> übernehme die korrekte Form und überarbeite field_mappings.xlxs entsprechend

- Beschreibung: Sie steht in cit:CI_OnlineResource/cit:description, nicht in mrd:MD_Distribution/mrd:description.
    -> verwende korrektes Feld und überarbeite field_mappings.xlxs entsprechend

- Titel der Distribution: «Datenshop» steht in cit:CI_OnlineResource/cit:name.
    -> verwende korrektes Feld und überarbeite field_mappings.xlxs entsprechend

- Sprache: mri:defaultLocale existiert nicht, es heisst mdb:defaultLocale.
-> verwende korrektes Feld und überarbeite field_mappings.xlxs entsprechend

- Online-Ressourcen: //mdb:distributionInfo//cit:CI_OnlineResource trifft auch die Webseite des Distributors (https://geoportal.lu.ch, Protokoll https). Die Pfade müssen auf mrd:transferOptions/…/mrd:onLine eingeschränkt werden.
-> schränke dies ein und überarbeite field_mappings.xlxs entsprechend


2. Kontakt, Publisher und Creator sind nur Namen. 
DCAT verlangt vcard:Kind bzw. foaf:Agent, idealerweise mit URI. Die Slug-Tabelle deckt nur den Owner ab. Für dct:publisher (geodaten@lu.ch) fehlt eine Zuordnung.
- die Slug-Tabelle dient nur zu, den Slug an dcat:identifier anzubringen, sonst soll er nicht beachtet werden
- erkläre den Sinn der Slug-Tabelle klar in der Dokumentation
- zeige mir Optionen, die ich hätte für dct:publisher, dct:contactPoint und dct:creator -> wie könnten diese aus eCH herausgelesen werden aus den Verfügbaren Beispielen?

3. Anzahl der Distributions ist offen. Es gibt 3 Formate, aber nur 1 Link (Shop-Seite, WWW:DOWNLOAD-APP). Das ist kein direkter Download, also kein dcat:downloadURL.
- Das Problem ist, dass dies eigentlich die accessURL ist. Verwende für dcat:downloadURL die gleiche URL wie für dcat:accessURL und setze das Format auf gpkg (default-mässig)?
- Weise dies klar in der Dokumentation aus


4. Fehlende Pflichtfelder. dct:issued der Distribution hat keine Quelle. Beim Dataset ist dct:modified nicht vorhanden. Das Datum 2025-09-03 in mdb:dateInfo gehört zu den Metadaten, nicht zum Datensatz.
- Mach mir einen Vorschlag, welches Feld ich wählen könnte. Könnte cat:versionDate verwendet werden?

5. Mehrsprachigkeit. Alle Texte sind nur Deutsch (#DE). Ich setze das Sprach-Tag @de aus dem Locale.
-> korrekt. schreib dies in Dokumentation

6. Weitere Felder ohne Zeile in der Tabelle. Diese Daten sind vorhanden:
- lineage, mit «unbekannt» bzw. «Grundlagen: Orthofoto, LK25» -> korrekt
- spatialResolution 25000, nur in Bienenstandorte -> Resolution nur dort ergänzen, wo diese in den Metadaten drin ist
- graphicOverview -> weg lassen aber in Doku ergänzen, dass dies wegelassen wurde
- Referenzsystem EPSG:2056 -> in Doku unter "offene Punkte" ergänzen, dass dies noch ausstehend ist
- alternateTitle, mit der Geopard-ID -> weg lassen
- 4 bzw. 2 Feature-Kataloge

7. Kleinigkeit in der Tabelle: 
- dct:covearge ist ein Tippfehler. -> korrigiere den Tippfehler

Codelisten

- Falsche codeList-Attribute. Bei owner, mdb:contact und dem Distributor fehlt der Doppelpunkt in http//…. Frequenz, Rollen und Schlagworttyp verweisen teils auf alte 19139-Listen. Ich werte deshalb nur @codeListValue aus und ignoriere die URL.
    -> kannst du in Script den Doppelpunkt an dieser Stelle ergänzen lassen, falls er fehlt?
- Frequenz. asNeeded und biannually brauchen eine Tabelle auf die EU-Frequency-Liste. Mein Vorschlag ist IRREG und ANNUAL_2. Das habe ich nicht gegen die Authority-Tabelle geprüft. biannually ist zudem mehrdeutig (zweimal jährlich oder alle zwei Jahre).
-> verwende diese Tabelle: https://publications.europa.eu/resource/authority/frequency
-> ergänze dies im Excel und in der Doku
-> asNeeded -> AS_NEEDED gemäss https://publications.europa.eu/resource/authority/frequency
-> biannually -> ANNUAL_2 gemäss https://publications.europa.eu/resource/authority/frequency

-> ergänze dies in der Doku

- Theme. Für ISO-Themenkategorien auf EU-Data-Theme gibt es kein offizielles 1:1-Mapping. Mein Vorschlag ist biota zu ENVI und farming zu AGRI. Dafür wäre eine zweite manuell gepflegte Tabelle sinnvoll.
-> mache einen Vorschlag für eine manuell gepflegte Tabelle
    -> welche Einträge haben wir in den Beispieldaten und welche Felder gibt es in der EU-Data-Theme-Liste?

- Sprache. ger (ISO 639-2) muss auf die EU-Language-Liste (DEU) übersetzt werden.
-> übersetze dies und erwähne es in der Doku

- Format und Media Type. Die Titel sind Freitext. SHP gibt es in der EU-File-Type-Liste. Bei GPKG und GDB konnte ich es nicht bestätigen. Hier braucht es eine Tabelle und einen Fallback.
    - erstelle eine Tabelle mit folgenden Einträgen gemäss https://publications.europa.eu/resource/authority/file-type:
        - SHP -> http://publications.europa.eu/resource/authority/file-type/SHP
        - GPKG -> http://publications.europa.eu/resource/authority/file-type/GPKG 
        - GGD -> http://publications.europa.eu/resource/authority/file-type/GDB

- Verfügbarkeit. onGoing hat laut deiner Tabelle keine direkte Entsprechung in dcatap:availability.
Lizenz. Ich setze terms_by fest. Beachte: In der Aufgabenstellung steht //dcat-ap.ch/… ohne Schema, in der Tabelle http://dcat-ap.ch/…. Ich habe in den Beispielen http:// verwendet.
-> korrigiere Aufgabenstellung

- Raumbezug. Das DCAT-AP-CH-Handbuch empfiehlt LINDAS-URIs für dct:spatial. Ich konnte das auf der Seite nur teilweise einsehen. Ob «Kanton Luzern» der richtigen LINDAS-URI zugeordnet wird, ist offen.
-> verwende hier den String. In der Doku unter offene Punkte erwähnen, dass hier eine LINDAS-URI zugeordnet werden sollte


Rückfragen
1. dcat:contactPoint: Soll die Quelle mdb:contact sein? Dort steht eine Person der Dienststelle Raum und Wirtschaft (Beispiel: Kilian Glaus, Kilian.Glaus@lu.ch). Oder soll es owner (lawa@lu.ch) sein, wie in der Tabelle angegeben?
- verwende den owner -> lawa@lu.ch

2. Distributions: Soll es eine Distribution (nur accessURL) oder drei geben, eine pro Format, jeweils mit derselben accessURL?
- nur eine Distribution mit Standardformat GPKG. 
- ergänze aber in Dokumentation, dass hier nicht direkt eine Distribution hinterlegt ist, sondern dass man nur auf die Landing Page kommt.

3. Fehlende Pflichtdaten: Soll bei dct:issued der Distribution das Dataset-Datum übernommen werden? Soll dct:modified leer bleiben oder aus dem Metadaten-Revisionsdatum befüllt werden?
- oben geklärt -> vermutlich cat:versionDate

4. Sprache und Landing Page: Soll dct:language aus mdb:defaultLocale abgeleitet werden, obwohl das die Metadatensprache ist? Soll die Shop-URL als dcat:landingPage dienen?
- verwende mdb:defaultLocale -> Schreib dies in Dokumentation
- Verwende Shop-URL -> Schreib dies in Dokumentation

5. Mapping-Tabellen: Soll ich für Frequenz, Theme, Sprache und Format je eine CSV-Tabelle analog zu organisation_slugs.csv anlegen? Ebenso für die Raum-URI?
Frequenz -> verwende die Zuordnung wie oben angegeben. Schreib dies in eine Tabelle. Greife nur auf diese Tabelle zurück, falls die Zuordnung nicht eindeutig ist. in Zukunft soll eine Warnung ausgegeben werden, wenn ein Eintrag nicht der Code-List zugeordnet werden kann.
Sprache -> wie oben vorgeschlagen
Theme -> bereite eine Tabelle vor mit den von dir vorgeschlagenen Adaptionen.
Format -> bereite eine Tabelle vor mit meiner Zuordnung.
Ergänze die Tabellen ebenfalls in der Dokumentation mit Hinweisen.

Zusatzfelder: Sollen lineage (als dct:provenance), Referenzsystem, graphicOverview (als foaf:thumbnail) und die Feature-Kataloge (als dct:conformsTo) übernommen werden? Die Aufgabenstellung verlangt «alle verfügbaren Felder».
- lasse die Felder weg, aber gib an, dass sie weg gelassen wurden


## Nachtrag

- `mdb:referenceSystemInfo` (z. B. EPSG:2056) wird in `dct:conformsTo` des Datasets geschrieben (siehe Dokumentation, Abschnitt 4.5).
- `[Source-Dataset-ID]` in `dct:identifier` wird aus `//mdb:identificationInfo//mri:citation/cit:CI_Citation/cit:alternateTitle/gco:CharacterString` gelesen (Geopard-ID, z. B. `EMGEZHRD_DS`) und nicht aus `mdb:metadataIdentifier`, weil dieser sich bei Versionsänderungen ändert (siehe Dokumentation, Abschnitt 5).
- `dct:format` der Distribution wird aus der URL der Verknüpfung (`cit:linkage`, Protokoll `WWW:DOWNLOAD-APP`) abgeleitet und nicht mehr auf GPKG gesetzt. Eine Seite ohne Dateiendung ergibt HTML (siehe Dokumentation, Abschnitt 6.5).
- `mri:purpose` wird, falls vorhanden, an den Text von `mri:abstract` angehängt (`dct:description`), weil Geopard die Beschreibung auf beide Felder aufteilt (siehe Dokumentation, Abschnitt 4.1).
- In `dct:description` des Datasets wird die Zeichenfolge `&nbsp;` durch ein Leerzeichen ersetzt (siehe Dokumentation, Abschnitt 4.1).
