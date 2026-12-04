# Dokumentation: Mapping eCH-0271 (ISO 19115-3) nach DCAT

Stand: 2026-11-24. Diese Dokumentation beschreibt die Regeln der Mapping-Pipeline und dient als Grundlage für den Build. Sie ergänzt die `Aufgabenstellung Mapping eCH-0271 - DCAT.md` und die überarbeitete Excel-Tabelle `field_mappings.xlsx`.

Status der Aussagen: Was als **Entscheid** bezeichnet ist, wurde vom Projektverantwortlichen festgelegt. Was als **Vorschlag** oder **provisorisch** bezeichnet ist, ist nicht bestätigt und im Abschnitt 9 (Offene Punkte) aufgeführt.

## 1. Ziel

Die Pipeline liest Metadaten-XML-Dateien im Standard eCH-0271 (ISO 19115-3, Profil che) und schreibt daraus DCAT-Metadaten (DCAT-AP CH) mit `rdflib`. Sie ist als Python-Modul (z. B. für Airflow) und als CLI-Tool nutzbar. Pro Eingabedatei wird **ein** Output-File pro Ausgabeformat geschrieben (siehe 1.1 und 1.2). Paketverwaltung mit `uv`.

### 1.1 Ein- und Ausgabeformate

Vorgabe aus der Aufgabenstellung:

| Richtung | Format | Status |
|---|---|---|
| Eingabe | XML der Metadaten im Standard eCH-0271 | verpflichtend |
| Ausgabe | JSON-LD | **Default, verpflichtend**, kompakt (compact). Wird in jedem Fall geschrieben |
| Ausgabe | TTL (Turtle) | optional |
| Ausgabe | RDF/XML | optional |

TTL und RDF/XML werden über ein Flag beim Methodenaufruf im Package und im CLI angefordert. JSON-LD wird immer ausgegeben, auch ohne Flag.

Umsetzung mit rdflib (Format-Namen in `Graph.serialize`):

| Ausgabeformat | `format=` | Dateiendung (Vorschlag) |
|---|---|---|
| JSON-LD | `json-ld` | `.jsonld` |
| Turtle | `turtle` | `.ttl` |
| RDF/XML | `xml` | `.rdf` |

**Entscheid:** JSON-LD wird **kompakt** (compact) geschrieben, nicht expandiert. Kompaktes JSON-LD braucht einen `@context`, der Präfixe und gegebenenfalls Eigenschaftsnamen definiert. Ohne Kontext erzeugt rdflib expandiertes JSON-LD. Die Pipeline muss deshalb einen Kontext übergeben:

```python
context = {
    "dcat": "http://www.w3.org/ns/dcat#",
    "dcterms": "http://purl.org/dc/terms/",
    "foaf": "http://xmlns.com/foaf/0.1/",
    "vcard": "http://www.w3.org/2006/vcard/ns#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}
g.serialize(destination=path, format="json-ld", context=context, auto_compact=True)
```

Der Code ist eine Skizze und wurde nicht ausgeführt.

**Entscheid zum `@context`:** Der Kontext enthält nur Präfixe (wie oben). Es gibt keine Definitionen einzelner Eigenschaftsnamen. Der Output enthält dann Schlüssel wie `dcterms:title` und Werte mit `@language` und `@value`. Das Präfix heisst `dcterms` (wie im EntryScape-Beispielaufruf des Anwenders). Es bezeichnet denselben Namensraum wie `dct` in den Tabellen dieser Dokumentation.

**Entscheid zu den Knoten-IDs:** EntryScape ersetzt die Adresse jeder Ressource beim Import selbst. Dataset und Distribution erhalten deshalb keine eigene URI, sondern einen Platzhalter als Blank Node: `"@id": "_:dataset"` und `"@id": "_:dist"`. Es darf keine eigene Adresse stehen (z. B. keine geocat-URL), sonst erscheint der Eintrag in EntryScape nicht in den Listen. In rdflib entspricht das `BNode("dataset")` und `BNode("dist")`. Die Pipeline schreibt nur Dateien und ruft die EntryScape-API nicht auf.

Beispiel des Zielformats (gekürzt):

```json
{
  "@context": {"dcat": "http://www.w3.org/ns/dcat#", "dcterms": "http://purl.org/dc/terms/"},
  "@id": "_:dataset",
  "@type": "dcat:Dataset",
  "dcterms:title": {"@language": "de", "@value": "Erdmandelgras: Einzelherde"}
}
```

Alle Formate werden aus demselben Graphen erzeugt. Die Daten sind in allen Dateien identisch, nur die Serialisierung unterscheidet sich. Wie viele Dateien entstehen, wenn mehrere Formate angefordert werden, ist in 9.2 als Rückfrage festgehalten.

### 1.2 Aufruf, Eingabe und Protokollierung

**Eingabe:**

- Wird eine **Datei** angegeben, wird nur diese Datei transformiert.
- Wird ein **Ordner** angegeben, werden alle XML-Dateien im Ordner transformiert.
- Eine **fehlerhafte Datei wird übersprungen**. Die Verarbeitung der übrigen Dateien läuft weiter. Als fehlerhaft gilt eine Datei, die nicht wohlgeformt ist oder bei der ein Pflicht-Wert für die Verarbeitung fehlt (siehe 3.7).

**Ausgabe:**

- Die Ausgabedatei hat denselben Namen wie die Eingabedatei, aber die Endung des Formats. Beispiel: `file1.xml` ergibt `file1.jsonld` und bei Bedarf `file1.ttl` und `file1.rdf`.
- Jede Eingabedatei wird in einen eigenen Graphen und in eine eigene Ausgabedatei geschrieben.
- Das Flag für Turtle heisst `--ttl`, das für RDF/XML `--rdfxml` (Entscheid). Im Python-Modul entsprechen ihnen gleichnamige Parameter.
- **Aufteilung (`--split`).** Mit dem Flag `--split` (Python-Modul: `split=True`) schreibt die Pipeline **zusätzlich** zum bisherigen JSON-LD zwei getrennte JSON-LD-Dateien. Das bisherige Output bleibt unverändert und wird wie bisher in den Ausgabeordner geschrieben. Ohne `--split` entstehen keine getrennten Dateien.
  - Ort: Unterordner `split` im Ausgabeordner (`--output-dir` bzw. Ordner der Eingabedatei). Der Ordner wird bei Bedarf angelegt.
  - Namen: `<Dateiname>_dataset.jsonld` und `<Dateiname>_distribution.jsonld`. Beispiel für `EINZBAUM_DS.xml`: `split/EINZBAUM_DS_dataset.jsonld` und `split/EINZBAUM_DS_distribution.jsonld`.
  - Inhalt `_dataset.jsonld`: der `dcat:Dataset`-Knoten mit dem Kontakt (`vcard:Kind`) und dem Publisher (`foaf:Agent`). Inhalt `_distribution.jsonld`: nur der `dcat:Distribution`-Knoten. Beide Dateien sind kompaktes JSON-LD mit demselben `@context` wie das bisherige Output.
  - Das Dataset behält `"dcat:distribution": {"@id": "_:dist"}`, die Distribution behält `"@id": "_:dist"`. Blank Nodes gelten nur innerhalb einer Datei. Beim getrennten Import zeigt die Verknüpfung deshalb ins Leere, bis die echte URI der Distribution eingesetzt ist. Das übernimmt der Import, nicht die Pipeline (siehe 9.2).
  - Es ist derselbe Graph wie im bisherigen Output, nur auf zwei Dateien verteilt. Es ändert sich nichts am Mapping.

**Protokollierung:**

- **Warnungen** (z. B. Wert nicht in einer Mapping-Tabelle, fehlende URL) werden in ein Log-File geschrieben.
- **Übersprungene Dateien** werden mit dem Dateinamen in ein Log-File geschrieben, mit dem Grund.
- **Name des Log-Files:** `ech2dcat_<YYYY-MM-DD>_<HH-MM-SS>.log` mit Datum und Uhrzeit des Laufbeginns in lokaler Zeit (Beispiel: `ech2dcat_2026-11-25_14-30-00.log`). Pro Lauf entsteht eine Datei. Jeder Eintrag trägt zusätzlich einen Zeitstempel.
- **Ort:** im Unterordner `logs` des Ausgabeordners (wird bei Bedarf angelegt), z. B. `output/logs/ech2dcat_2026-11-25_14-30-00.log`. Die Ausgabedateien liegen weiter direkt im Ausgabeordner. Der Parameter `--log-file` überschreibt Name und Ort.
- **Ausgabeordner:** Standard ist der Ordner der Eingabedatei. Der Parameter `--output-dir` legt einen anderen Ordner fest.

## 2. Verzeichnisse und Dateien

| Pfad | Inhalt |
|---|---|
| `metadata/ech0271/` | Beispieldaten (eCH-0271-XML) |
| `mappings/` | Alle Mapping-Tabellen (CSV, UTF-8, Komma). Wird später Teil des Packages |
| `docs/field_mappings.xlsx` | Überarbeitete Mapping-Tabelle mit den Entscheiden dieser Dokumentation |
| `docs/Claude-outputs/field_mappings_original_20261124.xlsx` | Sicherung der ursprünglichen Mapping-Tabelle |
| `docs/Claude-outputs/rdflib_examples.py` | Beispiel-Code für das Mapping mit rdflib (Skizze, nicht lauffähig getestet) |

In `field_mappings.xlsx` enthält die Spalte J enthält den Entscheid je Feld, die Spalte K die zugehörige Mapping-Tabelle. Das Blatt `Zusatzfelder` listet Felder ohne Zeile in der ursprünglichen Tabelle.

## 3. Allgemeine Regeln

1. **Namespaces.** Die Namespaces werden aus dem Wurzelelement der jeweiligen XML-Datei gelesen (`mdb`, `mri`, `mrd`, `cit`, `gco`, `lan`, `che`, `gex`, `mcc`, `mmi`, `mrc`, `gfc`, `cat`).
2. **Elementnamen mit `che:`.** Im Profil che heissen einige Elemente anders als im ISO-Kern, z. B. `che:CHE_MD_LegalConstraints` statt `mco:MD_LegalConstraints` und `che:CHE_MD_MaintenanceInformation`. XPaths dürfen nicht auf den ISO-Kernnamen beschränkt werden.
3. **Codelisten-Werte.** Ausgewertet wird nur `@codeListValue`. Die URL im Attribut `@codeList` wird nicht für das Mapping verwendet.
4. **Normalisierung von `@codeList`.** In den Beispielen fehlt im Attribut `codeList` bei `cit:CI_RoleCode` (in `mdb:contact`, beim Owner und beim Distributor) der Doppelpunkt (`http//standards...`). Die Pipeline ergänzt den Doppelpunkt vor der Verarbeitung, falls ein Wert mit `http//` oder `https//` beginnt. Für das Ergebnis ist das ohne Auswirkung, solange nur `@codeListValue` verwendet wird. Es verhindert aber Fehler, falls später doch die URL gelesen wird. Weitere veraltete Verweise werden ignoriert, siehe 9.3.
5. **Mehrsprachigkeit.** Alle Texte in den Beispielen sind nur deutsch (`#DE`). Das Sprach-Tag wird aus dem Locale abgeleitet: `#DE` wird zu `@de`. Gibt es nur einen `gco:CharacterString` ohne Locale, wird `@de` verwendet. Übersetzungen (FR, IT, EN) sind in den Beispielen nicht vorhanden. Wenn `lan:LocalisedCharacterString` mit anderen Locales vorkommt, werden sie als zusätzliche Literale mit dem entsprechenden Tag ausgegeben.
6. **Warnungen.** Kann ein Wert keiner Codeliste zugeordnet werden (Frequenz, Theme, Sprache, Format), schreibt die Pipeline eine Warnung mit Dateiname, Feld und Wert ins Log-File (siehe 1.2) und lässt das betroffene Feld im Output weg. Sie bricht nicht ab.
7. **Fehler.** Die betroffene Datei wird übersprungen und mit Dateinamen und Grund im Log-File vermerkt (siehe 1.2). Die Pipeline läuft mit den übrigen Dateien weiter. Gründe sind: nicht wohlgeformtes XML, fehlender oder ungültiger `cit:alternateTitle` (Dataset-ID), fehlendem Owner, Owner ohne E-Mail-Adresse oder fehlendem Slug in `organisation_slugs.csv` (siehe Abschnitt 5).
8. **Ein Output-File pro Eingabedatei und Format.** Jede Eingabedatei ergibt einen Graphen. Dieser wird als JSON-LD (immer) und optional als TTL und RDF/XML serialisiert (Abschnitte 1.1 und 1.2). Die Datensatz-URIs sind offen (Abschnitt 9).

## 4. Mapping der Felder

Die XPaths sind verkürzt. Die vollständigen Pfade stehen in `field_mappings.xlsx`.

### 4.1 dcat:Dataset

| DCAT | Verpflichtung | Quelle in eCH-0271 | Regel |
|---|---|---|---|
| `dct:title` | mandatory | `mri:citation//cit:title` | Sprach-Tag aus Locale |
| `dct:description` | mandatory | `mri:abstract`, ergänzt um `mri:purpose` | Sprach-Tag aus Locale. **Entscheid**: Ist `mri:purpose` vorhanden und nicht leer, wird sein Text an den Text von `mri:abstract` **angehängt**, getrennt durch eine Leerzeile (`\n\n`). Grund: Geopard teilt die Beschreibung heute auf die beiden Felder auf. Der Text von `mri:purpose` wird in derselben Sprache gelesen (`#DE` zu `@de`). Fehlt `mri:purpose`, bleibt es beim Text von `mri:abstract`. Es entsteht ein einziges `dct:description` je Sprache. **Entscheid zu `&nbsp;`**: Enthält der Text die Zeichenfolge `&nbsp;` (in der XML-Datei als `&amp;nbsp;` geschrieben, z. B. in `ISARIPTA_DS` und `LRIWALDX_DS`), wird sie durch ein Leerzeichen ersetzt. Das geschieht vor dem Entfernen von Leerzeichen am Rand und gilt für den zusammengesetzten Text von `dct:description` des Datasets |
| `dct:identifier` | mandatory | `mri:citation/cit:CI_Citation/cit:alternateTitle/gco:CharacterString` | **Entscheid**: `[Dataset-ID]@[Slug]`, z. B. `EMGEZHRD_DS@buwd-lawa`. Die Dataset-ID ist die Geopard-ID aus `cit:alternateTitle`, nicht die UUID der Metadaten. Begründung und Details in Abschnitt 5 |
| `dct:publisher` | mandatory | `mri:pointOfContact` mit Rolle `publisher` | **Entscheid**: `foaf:Agent` mit URI und `foaf:name`, siehe 4.6 |
| `dct:creator` | optional | `mri:pointOfContact` mit Rolle `owner` (Data Owner, «Zuständige Stelle» in Geopard) | **Entscheid**: wird nicht nach DCAT geschrieben. Der Owner dient nur für `dcat:contactPoint` und für den Slug in `dct:identifier` |
| `dcat:contactPoint` | mandatory | `mri:pointOfContact` mit Rolle `owner` | **Entscheid**: Owner. `vcard:Kind` mit `vcard:fn` (Name) und `vcard:hasEmail` (`mailto:`) |
| `dcat:distribution` | mandatory | `mdb:distributionInfo` | **Entscheid**: genau eine Distribution, siehe 4.2 |
| `dct:issued` | conditional | `mri:citation//cit:CI_Date` | Reihenfolge `publication`, `creation`, `revision`. In den Beispielen `creation` (2021-09-21 bzw. 2026-03-14) |
| `dct:modified` | conditional | `cat:versionDate` des Feature-Katalogs | **Entscheid**: neuestes Datum aller Feature-Kataloge (`cat:versionDate`), Revisionsdatum der Metadaten |
| `dcat:theme` | conditional | `mri:topicCategory` | Über `theme_mapping.csv` |
| `dcat:landingPage` | conditional | Online-Ressource mit Protokoll `WWW:DOWNLOAD-APP` | **Entscheid**: Shop-URL, siehe 4.3 |
| `dct:language` | conditional | `mdb:defaultLocale//lan:LanguageCode/@codeListValue` | **Entscheid**: aus `mdb:defaultLocale`, über `language_mapping.csv`. Siehe 4.4 |
| `dcat:keyword` | optional | `mri:descriptiveKeywords//mri:keyword` | Sprach-Tag aus Locale |
| `dct:spatial` | optional | `mri:extent//gex:description` | **Entscheid**: Der Text wird über die Tabelle `spatial_mapping.csv` einer IRI zugeordnet (z. B. «Kanton Luzern» zu `https://ld.admin.ch/canton/3`), siehe 6.6. Ohne Eintrag steht der Text als String im Feld und die Pipeline schreibt eine Warnung |
| `dct:accrualPeriodicity` | optional | `che:CHE_MD_MaintenanceInformation//@codeListValue` | Über `frequency_mapping.csv` |
| `dct:temporal`, `dct:relation`, `dcat:qualifiedRelation`, `foaf:documentation` | optional | | In den Beispielen nicht vorhanden. Wird gemappt, wenn die Quelle vorhanden ist |
| `dct:conformsTo` | optional | `mdb:referenceSystemInfo//mrs:referenceSystemIdentifier//mcc:code/gco:CharacterString` | **Entscheid**: das Referenzsystem wird hierhin geschrieben, siehe 4.5. Feature-Kataloge werden nicht übernommen (Abschnitt 7) |
| `dct:coverage` | deprecated | | Wird ignoriert |

### 4.2 dcat:Distribution

**Entscheid:** Pro Datensatz wird genau eine Distribution erzeugt.

**Wichtiger Hinweis zur Quelle.** In den eCH-Metadaten ist keine direkte Distribution hinterlegt. Es gibt nur einen Link zur Produktseite im Geodatenshop (Protokoll `WWW:DOWNLOAD-APP`, Beispiel `https://daten.geo.lu.ch/produkt/meta/BIENSTAO_DS`). Man gelangt über diesen Link auf eine Seite (Landing Page) und nicht direkt zu einer Datei. Dazu enthalten die Metadaten drei Formate (`gdb`, `shp`, `gpkg`) ohne Zuordnung zu einzelnen Download-Links.

Daraus ergeben sich diese Festlegungen:

- `dcat:accessURL` und `dcat:downloadURL` erhalten **denselben Wert**, die Shop-URL. Fachlich ist das eine `accessURL`. `dcat:downloadURL` ist nur gesetzt, weil es eine Anforderung so festlegt, und bezeichnet keinen direkten Download.
- `dct:format` wird aus der Verknüpfung (`cit:linkage`) der Online-Ressource abgeleitet, die auch `dcat:accessURL` liefert (Regel in 6.5). Bei einer Seite ohne Dateiendung wie `https://daten.geo.lu.ch/produkt/meta/ISARIPTA_DS` ist das **HTML**. Die drei Formate in `mrd:distributionFormat` (`gdb`, `shp`, `gpkg`) werden dafür nicht verwendet. Es gibt keinen Standardwert GPKG mehr.
- `dcat:landingPage` des Datensatzes zeigt auf dieselbe URL.

| DCAT | Verpflichtung | Quelle in eCH-0271 | Regel |
|---|---|---|---|
| `dcat:accessURL` | mandatory | `mrd:transferOptions/…/mrd:onLine/cit:CI_OnlineResource` mit Protokoll `WWW:DOWNLOAD-APP`, `cit:linkage` | Nicht die Webseite des Distributors verwenden (liegt unter `mrd:distributor`, Protokoll `https`) |
| `dcat:downloadURL` | optional | wie `dcat:accessURL` | Siehe oben |
| `dct:license` | mandatory | `mri:resourceConstraints/mco:MD_Constraints/mco:useLimitation` | Siehe Abschnitt 6.1 |
| `dct:issued` | mandatory | `cat:versionDate` | **Entscheid**: neuestes `cat:versionDate` (wie `dct:modified` des Datasets) |
| `dct:title` | conditional | `cit:CI_OnlineResource/cit:name` | Beispiel «Datenshop» |
| `dct:description` | conditional | `cit:CI_OnlineResource/cit:description` | Beispiel «Produktansicht» bzw. «Produktansicht Geodatenshop» |
| `dct:format` | conditional | `mrd:MD_Distribution/mrd:distributionFormat/…/cit:title` | **Entscheid**: wird aus der URL von `cit:linkage` abgeleitet (Dateiendung, sonst HTML), siehe 6.5. Die Formate in `mrd:distributionFormat` werden nicht verwendet |
| `dcat:byteSize`, `dct:modified`, `dct:language`, `dct:identifier`, `dct:coverage`, `foaf:page`, `dcat:temporalResolution`, `dcat:accessService`, `dct:conformsTo` (an der Distribution) | | | Keine Quelle in den Beispielen. Nicht ausgegeben |
| `dcat:mediaType` | conditional | | **Entscheid**: wird nicht nach DCAT gemappt. Es gibt keine Quelle in den Metadaten |
| `dcatap:availability` | optional | `mri:status//mcc:MD_ProgressCode` | **Entscheid**: wird nicht nach DCAT gemappt (Beispielwert `onGoing`, keine Zuordnung zum EU-Vokabular) |
| `dct:rights` | deprecated | | Wird ignoriert (ersetzt durch `dct:license`) |

### 4.3 Landing Page

**Entscheid:** Die Shop-URL (`WWW:DOWNLOAD-APP`) dient als `dcat:landingPage` des Datensatzes. Ein Link mit Protokoll `WWW:LINK`, wie ihn das Handbuch für DCAT-AP CH v2 vorsieht, ist in den Beispielen nicht vorhanden.

### 4.4 Sprache

**Entscheid:** `dct:language` wird aus `mdb:defaultLocale` abgeleitet. Das ist die Sprache der **Metadaten** und nicht notwendigerweise die der Daten. Die Zuordnung `ger` zu `DEU` erfolgt über `language_mapping.csv`. In den Beispielen ist der Wert in beiden Dateien `ger`.

### 4.5 Referenzsystem (dct:conformsTo)

**Entscheid:** `mdb:referenceSystemInfo` wird nach `dct:conformsTo` des Datasets geschrieben. Beide Beispiele enthalten `EPSG:2056` (`mrs:referenceSystemIdentifier/mcc:MD_Identifier/mcc:code`).

Regel (Entscheid, die URI-Form ist geprüft):

1. Wert lesen und Leerzeichen entfernen.
2. Passt der Wert auf `EPSG:<Zahl>`, wird die URI `http://www.opengis.net/def/crs/EPSG/0/<Zahl>` gebildet. Beispiel: `EPSG:2056` wird zu `http://www.opengis.net/def/crs/EPSG/0/2056`.
3. Passt der Wert nicht, gibt die Pipeline eine Warnung aus und lässt das Feld weg.
4. Mehrere `mdb:referenceSystemInfo` ergeben mehrere `dct:conformsTo`.

```python
from rdflib import URIRef
from rdflib.namespace import DCTERMS

g.add((ds, DCTERMS.conformsTo, URIRef("http://www.opengis.net/def/crs/EPSG/0/2056")))
```

### 4.6 Publisher (dct:publisher)

`dct:publisher` ist in DCAT-AP CH verpflichtend (1..1) und vom Typ `foaf:Agent`. Das Handbuch von opendata.swiss verwendet dafür einen `foaf:Agent` mit URI und einem `foaf:name` pro Sprache.

**Entscheid:** Die Quelle ist der Block `mri:pointOfContact` mit Rolle `publisher`. Die URI wird **aus den Metadaten selbst** gelesen. Eine zusätzliche Tabelle gibt es nicht.

| Bestandteil | Quelle in eCH-0271 | Beispiel |
|---|---|---|
| `rdf:about` (URI) | `…/che:CHE_CI_Organisation/cit:contactInfo/cit:CI_Contact/cit:onlineResource/cit:CI_OnlineResource/cit:linkage/gco:CharacterString` | `https://geoportal.lu.ch/` |
| `foaf:name` | `…/che:CHE_CI_Organisation/cit:name/gco:CharacterString`, Sprach-Tag aus dem Locale | «Kanton Luzern, Abteilung Geoinformation»@de |
| `foaf:mbox` | `.//cit:electronicMailAddress/gco:CharacterString` im selben `pointOfContact`, als `mailto:`-URI | `mailto:geodaten@lu.ch` |

Erwarteter Output (RDF/XML-Darstellung):

```xml
<dct:publisher>
  <foaf:Agent rdf:about="https://geoportal.lu.ch/">
    <foaf:name xml:lang="de">Kanton Luzern, Abteilung Geoinformation</foaf:name>
    <foaf:mbox rdf:resource="mailto:geodaten@lu.ch"/>
  </foaf:Agent>
</dct:publisher>
```

Regeln:

- Die URI wird **unverändert** übernommen. Im Publisher-Block steht `https://geoportal.lu.ch/` mit Schrägstrich am Ende. Bei `mdb:contact` und beim Distributor steht dieselbe Webseite ohne Schrägstrich (`https://geoportal.lu.ch`). Es wird nicht normalisiert, und es wird nur der Wert aus dem Publisher-Block verwendet.
- Fehlt im Publisher-Block eine Online-Ressource, schreibt die Pipeline einen Blank Node `foaf:Agent` mit `foaf:name` und gibt eine Warnung aus.
- Fehlt der Block mit Rolle `publisher` ganz, gibt die Pipeline eine Warnung aus und lässt das Feld weg (Entscheid). Sie bricht nicht ab. Das Feld ist mandatory, der Output ist dann nicht vollständig konform.
- Die E-Mail-Adresse wird als `foaf:mbox` ergänzt (Entscheid). Fehlt sie im Block, entfällt `foaf:mbox` ohne Warnung. Das Handbuch von opendata.swiss zeigt für den Publisher nur den Namen, `foaf:mbox` ist eine Ergänzung.
- Die URI kann nicht über eine Tabelle überschrieben werden (Entscheid). Die Slug-Tabelle wird für den Publisher nicht verwendet (Abschnitt 5).

Betrachtete Alternativen für die Quelle (Werte aus den Beispielen):

| Option | Wert im Beispiel | Beurteilung |
|---|---|---|
| Rolle `publisher` | «Kanton Luzern, Abteilung Geoinformation», `geodaten@lu.ch`, `https://geoportal.lu.ch/` | **gewählt** |
| Distributor-Kontakt (`mrd:distributorContact`) | «Dienststelle Raum und Wirtschaft (rawi)», Person «Geodaten Kanton Luzern», `geodaten@lu.ch` | andere Organisation |
| `mdb:contact` (Metadatenkontakt) | «Dienststelle Raum und Wirtschaft (rawi)», persönliche E-Mail | andere Organisation, Person |
| Fester Wert in der Konfiguration | «Kanton Luzern, Abteilung Geoinformation» | nicht nötig, solange die Metadaten den Block enthalten |

```python
from rdflib import BNode, Literal, URIRef
from rdflib.namespace import DCTERMS, FOAF, RDF

agent = URIRef("https://geoportal.lu.ch/")  # from cit:linkage; BNode() if missing
g.add((agent, RDF.type, FOAF.Agent))
g.add((agent, FOAF.name, Literal("Kanton Luzern, Abteilung Geoinformation", lang="de")))
g.add((agent, FOAF.mbox, URIRef("mailto:geodaten@lu.ch")))
g.add((ds, DCTERMS.publisher, agent))
```

### 4.7 Katalog (dcat:Catalog)

**Entscheid:** Die Ausgabe enthält **keinen** `dcat:Catalog`-Knoten und kein `dcat:dataset`. Die Zuordnung zum Katalog erfolgt in EntryScape über den Kontext, in den importiert wird (im Beispielaufruf `context=4`), nicht über die Datei. Damit entfällt die Frage nach Titel, Beschreibung und Publisher des Katalogs. Die URI `https://luzern.entryscape.net/catalog` wird nicht verwendet.

## 5. dct:identifier und die Slug-Tabelle

`dct:identifier` hat die Form `[Source-Dataset-ID]@[Source-Organisation-ID]`, so verlangt es DCAT-AP CH.

- **Source-Dataset-ID:** Inhalt von `//mdb:identificationInfo//mri:citation/cit:CI_Citation/cit:alternateTitle/gco:CharacterString` (Beispiel `EMGEZHRD_DS`). Erlaubt sind die Zeichen `A-Za-z`, `0-9`, `-` und `_`. Gelesen wird nur der Text in `gco:CharacterString`, nicht die lokalisierten Texte in `lan:PT_FreeText`. Leerzeichen am Rand werden entfernt. Fehlt das Feld, ist es leer oder enthält es andere Zeichen, wird die Datei übersprungen und im Log-File vermerkt (siehe 3.7).
- **Source-Organisation-ID:** der Slug der Organisation auf opendata.swiss. Er steht nicht in den XML-Dateien.

**Warum `cit:alternateTitle` und nicht `mdb:metadataIdentifier`.** Bisher war die UUID aus `//mdb:metadataIdentifier/mcc:MD_Identifier/mcc:code/gco:CharacterString` vorgesehen. Diese UUID ist nicht stabil: Eine neue Version der Metadaten führt zu einem veränderten `mdb:metadataIdentifier`. Der `dct:identifier` würde sich dann bei jeder Versionsänderung ändern, und die Plattform würde denselben Datensatz als neuen Eintrag behandeln. `cit:alternateTitle` enthält die Geopard-ID des Datensatzes (z. B. `EMGEZHRD_DS`, `BIENSTAO_DS`). Sie bleibt über Versionen hinweg gleich und ist deshalb als dauerhafter Identifikator geeignet. Alle acht Beispieldateien in `metadata/ech0271/` enthalten genau ein solches Feld. Die Geopard-ID ist ein Kürzel. Sie ist nur innerhalb der Organisation eindeutig, deshalb ist der Slug nach dem `@` wichtig.

**Zweck der Slug-Tabelle (`mappings/organisation_slugs.csv`).** Die Tabelle liefert ausschliesslich den Slug für den Teil nach dem `@` in `dct:identifier`. Sie wird manuell gepflegt. Spalten: `Organisation`, `E-Mail`, `Slug`. Der Schlüssel ist die E-Mail-Adresse des Owners (`cit:electronicMailAddress` im Block `pointOfContact` mit Rolle `owner`). Beispiel: `lawa@lu.ch`.

Die Tabelle wird **für nichts anderes** verwendet. Sie liefert keine URIs für `dct:publisher` oder `dcat:contactPoint`.

Regeln:

- Vergleich der E-Mail-Adresse ohne Beachtung der Gross- und Kleinschreibung und ohne Leerzeichen am Rand.
- Der Slug darf nur `A-Za-z`, `0-9`, `-` und `_` enthalten. Ungültige oder fehlende Slugs führen dazu, dass die Datei übersprungen und im Log-File vermerkt wird.
- Aktueller Eintrag: `lawa@lu.ch` hat den Slug `buwd-lawa`.

## 6. Mapping-Tabellen

Alle Tabellen liegen in `mappings/`. Das Format ist CSV (UTF-8, Komma, Kopfzeile). Alle Tabellen werden manuell gepflegt.

### 6.1 Lizenz (`license_mapping.csv`)

Das Feld `mco:otherConstraints` in `che:CHE_MD_LegalConstraints` enthält nur «ZBS-GeoIV» und wird ignoriert. Die Lizenz steht in `mco:MD_Constraints/mco:useLimitation`. In den Beispielen gibt es dort zwei Einträge: «öffentlich zugängliche Geobasisdaten» (keine Lizenz) und «Freie Nutzung. Quellenangabe ist Pflicht.».

Regel:

1. Alle `useLimitation`-Texte lesen (Leerzeichen normalisieren).
2. Der erste Text, der in der Spalte `source_text` vorkommt, bestimmt die URI.
3. Kommt kein Text vor, gilt der Default (`is_default = true`): «Freie Nutzung. Quellenangabe ist Pflicht.» (`terms_by`). Das gilt auch, wenn `useLimitation` zwar Texte enthält, aber keiner in der Tabelle steht (Entscheid).

| source_text | license_uri |
|---|---|
| Freie Nutzung | https://opendata.swiss/terms-of-use#terms_open |
| Freie Nutzung. Quellenangabe ist Pflicht. (Default) | https://opendata.swiss/terms-of-use#terms_by |
| Freie Nutzung. Kommerzielle Nutzung nur mit Bewilligung des Datenlieferanten zulässig. | https://opendata.swiss/terms-of-use#terms_ask |
| Freie Nutzung. Quellenangabe ist Pflicht. Kommerzielle Nutzung nur mit Bewilligung des Datenlieferanten zulässig. | https://opendata.swiss/terms-of-use#terms_by_ask |

Die Zuordnung stammt vom Projektverantwortlichen gemäss https://dcat-ap.ch/vocabulary/licenses/20240716.html. In der ursprünglichen Excel-Tabelle standen noch URIs der Form `http://dcat-ap.ch/vocabulary/licenses/terms_by`. Diese gelten nicht mehr.

### 6.2 Frequenz (`frequency_mapping.csv`)

Spalten: `iso_code`, `eu_frequency_code`, `eu_frequency_uri`. Zielvokabular: http://publications.europa.eu/resource/authority/frequency. Ausgewertet wird `@codeListValue` von `mmi:MD_MaintenanceFrequencyCode`.

| ISO-Code | EU-Code | Status |
|---|---|---|
| `asNeeded` | `AS_NEEDED` | Entscheid (EMGEZHRD_DS) |
| `biannually` | `ANNUAL_2` | Entscheid (BIENSTAO_DS), gemeint ist zweimal jährlich |

Die weiteren Zeilen (z. B. `daily` zu `DAILY`, `irregular` zu `IRREG`) kommen in den Beispielen nicht vor. Die gesamte Tabelle wurde vom Projektverantwortlichen von Hand geprüft.

**Entscheid:** Die Zuordnung erfolgt **immer** über diese Tabelle. Kommt ein ISO-Code nicht in der Tabelle vor, schreibt die Pipeline eine Warnung ins Log-File (siehe 3.6) und `dct:accrualPeriodicity` entfällt.

### 6.3 Theme (`theme_mapping.csv`)

Zielvokabular: http://publications.europa.eu/resource/authority/data-theme. Es gibt kein offizielles Mapping von ISO-Themenkategorien (`MD_TopicCategoryCode`) auf diese Liste. Die Tabelle ist daher manuell zu pflegen.

Einträge in den Beispieldaten:

| Beispieldatei | ISO-Themenkategorie | Zuordnung |
|---|---|---|
| EMGEZHRD_DS | `biota` | `ENVI` |
| BIENSTAO_DS | `farming` | `AGRI` |

Die EU-Liste enthält 14 Codes: AGRI, ECON, EDUC, ENER, ENVI, GOVE, HEAL, INTR, JUST, OP_DATPRO, REGI, SOCI, TECH, TRAN. Die Tabelle enthält alle 19 ISO-Kategorien, alphabetisch sortiert, mit den Spalten `iso_topic_category`, `eu_theme_code` und `eu_theme_uri`. Die Zuordnung wurde vom Projektverantwortlichen von Hand geprüft. Gegenüber dem ursprünglichen Vorschlag wurden `intelligenceMilitary` und `planningCadastre` auf `GOVE` und `utilitiesCommunication` auf `ENER` gesetzt. Eine ISO-Kategorie, die nicht in der Tabelle steht, führt zu einer Warnung (siehe 3.6) und `dcat:theme` entfällt.

### 6.4 Sprache (`language_mapping.csv`)

`ger` (ISO 639-2) wird zu `DEU` übersetzt (http://publications.europa.eu/resource/authority/language/DEU). Ebenso `fre` zu `FRA`, `ita` zu `ITA`, `eng` zu `ENG`. Diese vier wurden in der EU-Liste bestätigt. **Entscheid:** Rätoromanisch (`roh`, `ROH`) wird ignoriert und ist nicht in der Tabelle. Ein Eintrag mit einem Sprachcode, der nicht in der Tabelle steht, erzeugt eine Warnung (siehe 3.6) und `dct:language` entfällt.

### 6.5 Format (`format_mapping.csv`)

**Entscheid:** Der Dateityp von `dct:format` wird aus der Verknüpfung abgeleitet, nicht aus den Formaten in `mrd:distributionFormat` und nicht mehr aus einem Standardformat GPKG.

Quelle ist die URL in `cit:linkage` der Online-Ressource mit Protokoll `WWW:DOWNLOAD-APP`, also dieselbe URL wie für `dcat:accessURL` (siehe 4.2). Die Tabelle hat die Spalten `source_label`, `file_type_code`, `file_type_uri`, `url_extension` und `is_default`:

| source_label | EU-File-Type | url_extension | is_default |
|---|---|---|---|
| ESRI Shapefile (.shp) | http://publications.europa.eu/resource/authority/file-type/SHP | `shp` | nein |
| OGC GeoPackage (.gpkg) | http://publications.europa.eu/resource/authority/file-type/GPKG | `gpkg` | nein |
| ESRI Geodatabase (.gdb) | http://publications.europa.eu/resource/authority/file-type/GDB | `gdb` | nein |
| Web page (HTML) | http://publications.europa.eu/resource/authority/file-type/HTML | `html` | **ja** |

Regel:

1. Aus dem Pfad der URL wird die Dateiendung des letzten Pfadteils gelesen (ohne Query und Fragment, Kleinschreibung). Beispiel: `.../daten.gpkg` ergibt `gpkg`.
2. Die Endung wird in der Spalte `url_extension` gesucht. Bei einem Treffer gilt der zugehörige Dateityp.
3. Hat die URL keine Dateiendung (Webseite, z. B. `https://daten.geo.lu.ch/produkt/meta/ISARIPTA_DS`), gilt der Eintrag mit `is_default = true`, also **HTML**.
4. Hat die URL eine Endung, die nicht in der Tabelle steht, schreibt die Pipeline eine Warnung (Dateiname, Wert, siehe 3.6) und lässt `dct:format` weg.

Beide Beispieldateien und alle Dateien in `metadata/ech0271` enthalten als Verknüpfung die Shop-Seite ohne Endung. Das Ergebnis ist deshalb überall HTML. Die Zeilen SHP, GPKG und GDB werden erst wirksam, wenn eine Verknüpfung direkt auf eine Datei zeigt. Die drei Codes SHP, GPKG, GDB und HTML existieren in der EU-Liste. `dcat:mediaType` wird nicht gesetzt (Entscheid, siehe 4.2).

### 6.6 Raumbezug (`spatial_mapping.csv`)

Die Tabelle ordnet dem Text eines Gebiets eine IRI zu. Spalten: `area_text`, `spatial_iri`.

| area_text | spatial_iri |
|---|---|
| Kanton Luzern | https://ld.admin.ch/canton/3 |
| Schweiz | https://ld.admin.ch/country/CHE |

**Entscheid:** Die Pipeline liest den Text aus `mri:extent//gex:description/gco:CharacterString`, normalisiert Leerzeichen und sucht ihn in der Spalte `area_text` (exakter Vergleich, Gross-/Kleinschreibung relevant).

- **Treffer:** `dct:spatial` erhält die IRI (`URIRef`).
- **Kein Treffer:** `dct:spatial` erhält wie bisher den String als Literal mit `@de`, und die Pipeline schreibt eine Warnung ins Log (Dateiname, Feld, Wert, siehe 3.6).
- Ist das Feld leer oder fehlt es, entfällt `dct:spatial` ohne Warnung (optionales Feld).

```python
area = norm(text)
iri = spatial_table.get(area)
if iri:
    g.add((ds, DCTERMS.spatial, URIRef(iri)))
else:
    g.add((ds, DCTERMS.spatial, Literal(area, lang="de")))
    log.warning("%s: no IRI for dct:spatial value %r in spatial_mapping.csv", name, area)
```

## 7. Bewusst weggelassene Felder

Diese Felder sind in den Metadaten vorhanden und werden **absichtlich nicht** nach DCAT übertragen. Die Aufgabenstellung verlangt «alle verfügbaren Felder». Die folgenden Ausnahmen wurden vom Projektverantwortlichen festgelegt.

| eCH-0271-Feld | Beispiel | Mögliches DCAT-Feld | Grund |
|---|---|---|---|
| `mdb:resourceLineage` | «unbekannt», «Grundlagen: Orthofoto, LK25» | `dct:provenance` | Entscheid: weglassen |
| `mri:graphicOverview` | geocat.ch-Vorschaubild | `foaf:thumbnail` | Entscheid: weglassen |
| `cit:alternateTitle` | `EMGEZHRD_DS` (Geopard-ID) | `dct:identifier` | Entscheid: wird als Dataset-ID für `dct:identifier` verwendet (Abschnitt 5). Nicht als `dct:alternative` ausgegeben |
| `mri:status//mcc:MD_ProgressCode` | `onGoing` (beide Dateien) | `dcatap:availability` | Entscheid: nicht nach DCAT mappen. Keine Zuordnung zum EU-Vokabular `availability` |
| Media Type der Formate | keine Quelle | `dcat:mediaType` | Entscheid: nicht nach DCAT mappen |
| `mri:pointOfContact` mit Rolle `owner` (Data Owner) | «Dienststelle Landwirtschaft und Wald (lawa)» | `dct:creator` | Entscheid: nicht nach DCAT schreiben. Der Owner wird nur für `dcat:contactPoint` und den Slug in `dct:identifier` gelesen |
| `mdb:contentInfo` (Feature-Kataloge) | `EMGEZHRD_V1_PT`, `BIENSTAO_V3_PT` | `dct:conformsTo` | Entscheid: weglassen. Nur `cat:versionDate` wird als Datumsquelle gelesen (siehe 9.2) |
| `gex:EX_GeographicBoundingBox` | | `dct:spatial` (Geometrie) | `dct:spatial` verwendet nur den Textwert bzw. die IRI aus 6.6 |
| `mri:spatialResolution` | 25000 (nur BIENSTAO_DS) | `dcat:spatialResolutionInMeters` | Entscheid: nicht übernehmen. Es ist ein Massstabsnenner (1:25000) und keine Auflösung in Metern |
| `mri:descriptiveKeywords` Typ, Thesaurus | | | Nur der Schlagwort-Text wird übernommen |

## 8. Beispiele mit rdflib

Skizzen, die Namen und Aufbau zeigen. Sie wurden **nicht ausgeführt**, weil `rdflib` in der Entwicklungsumgebung nicht installiert werden konnte. Eine vollständigere Fassung liegt in `docs/Claude-outputs/rdflib_examples.py`.

```python
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import DCAT, DCTERMS, FOAF, RDF, VCARD, XSD

g = Graph()
ds = BNode("dataset")  # placeholder, EntryScape assigns the real address on import
g.add((ds, RDF.type, DCAT.Dataset))

# dct:identifier = Geopard ID (cit:alternateTitle) @ organisation slug
g.add((ds, DCTERMS.identifier, Literal("EMGEZHRD_DS@" + slug)))

# Language-tagged literal derived from the locale "#DE"
g.add((ds, DCTERMS.title, Literal("Erdmandelgras: Einzelherde", lang="de")))

# dcat:contactPoint from the owner
contact = BNode()
g.add((contact, RDF.type, VCARD.Kind))
g.add((contact, VCARD.fn, Literal("Dienststelle Landwirtschaft und Wald (lawa)", lang="de")))
g.add((contact, VCARD.hasEmail, URIRef("mailto:lawa@lu.ch")))
g.add((ds, DCAT.contactPoint, contact))

# Code list values are URIs from the mapping tables
g.add((ds, DCTERMS.accrualPeriodicity,
       URIRef("http://publications.europa.eu/resource/authority/frequency/AS_NEEDED")))
g.add((ds, DCAT.theme,
       URIRef("http://publications.europa.eu/resource/authority/data-theme/ENVI")))
g.add((ds, DCTERMS.issued, Literal("2021-09-21", datatype=XSD.date)))

# The single distribution: accessURL and downloadURL carry the same shop URL
dist = BNode("dist")
shop = URIRef("https://daten.geo.lu.ch/produkt/meta/EMGEZHRD_DS")
g.add((dist, RDF.type, DCAT.Distribution))
g.add((dist, DCAT.accessURL, shop))
g.add((dist, DCAT.downloadURL, shop))
g.add((dist, DCTERMS.format,
       URIRef("http://publications.europa.eu/resource/authority/file-type/HTML")))  # derived from the shop URL (no file extension)
g.add((dist, DCTERMS.license, URIRef("https://opendata.swiss/terms-of-use#terms_by")))
g.add((ds, DCAT.distribution, dist))
```

## 9. Offene Punkte

### 9.1 Felder und Werte, die nicht zugeordnet werden konnten

| Thema | Befund in den Beispielen | Folge |
|---|---|---|
| **Referenzsystem** | `mdb:referenceSystemInfo` enthält `EPSG:2056` | Wird nach `dct:conformsTo` geschrieben (Entscheid, siehe 4.5). Die URI-Form ist geprüft |
| **Raumbezug** | `dct:spatial` ist der Text «Kanton Luzern» | **Entschieden**: Zuordnung zu einer IRI über `spatial_mapping.csv` (6.6). Ohne Eintrag bleibt der String und es gibt eine Warnung. Die IRI für «Kanton Luzern» ist die LINDAS-IRI des Kantons (`https://ld.admin.ch/canton/3`). Die Tabelle wird von Hand gepflegt, weitere Gebiete müssen ergänzt werden |
| **Theme** | `biota` und `farming` | Es gibt kein offizielles Mapping. Die Tabelle mit allen 19 ISO-Kategorien wurde von Hand geprüft (siehe 6.3). Offen bleibt die Abstimmung mit den EU-Vorgaben, falls sich die Liste ändert |
| **Frequenz** | `asNeeded`, `biannually` | Zugeordnet (`AS_NEEDED`, `ANNUAL_2`). Die Tabelle wurde von Hand geprüft. Nicht vorhandene Codes erzeugen eine Warnung |
| **Format** | Die Verknüpfung ist die Shop-Seite ohne Dateiendung. Die drei Formate in `mrd:distributionFormat` (`gdb`, `shp`, `gpkg`) sind Freitext und nicht einzelnen Links zugeordnet | **Entscheid für Version 1**: Der Dateityp wird aus der URL der Verknüpfung abgeleitet (Dateiendung, sonst HTML), siehe 6.5. Unbekannte Endungen erzeugen eine Warnung. **Offen für Version 2 des Mappings**: Das Format der Distribution muss besser aus eCH abgeleitet werden. Heute liefert die Shop-URL immer HTML, und die tatsächlich angebotenen Formate (SHP, GPKG, GDB) gehen verloren. Zu klären ist, wie die Formate aus `mrd:distributionFormat` oder aus direkten Download-Links den Distributions zugeordnet werden (siehe auch 4.2 und Verbesserungsvorschlag 16 für Geopard) |
| **Sprache** | `ger` aus `mdb:defaultLocale` | Das ist die Metadatensprache. Rätoromanisch (`roh`) wird bewusst ignoriert (Entscheid) |
| **Lizenz** | Text in `useLimitation` nicht in der Tabelle | **Entscheid**: Fallback `terms_by` (siehe 6.1) |
| **Themen ohne Quelle** | `dct:temporal`, `dct:relation`, `dcat:qualifiedRelation`, `foaf:documentation`, Distribution: `byteSize`, `mediaType`, `modified`, `language`, `identifier`, `foaf:page`, `temporalResolution`, `accessService`, `conformsTo` | In den Beispielen nicht vorhanden. Nicht ausgegeben |
| **Weggelassene Felder** | siehe Abschnitt 7 | Bewusst nicht übertragen |
| **Mehrsprachigkeit** | Alle Texte nur `#DE` | Es gibt keine FR-, IT- oder EN-Texte. DCAT-AP CH verlangt mindestens eine der Sprachen en, de, fr, it, das ist erfüllt |

### 9.2 Entscheide und Prüfungen, die noch ausstehen

Entschieden und aus dieser Liste entfernt: Datum für `dct:modified` und `dct:issued` (`cat:versionDate`), Frequenz-Logik (immer Tabelle), Katalog (kein Katalog-Knoten, 4.7), Dataset-URI (Blank-Node-Platzhalter, 1.1), Flag-Namen, Dateinamen der Ausgabe, URI-Form für `dct:conformsTo`, Verhalten bei fehlerhaften Dateien, Ablage der Warnungen, Log-File-Name mit Datum und Uhrzeit, Ausgabeordner (neben der Eingabedatei, `--output-dir`).

1. **Import-Test in EntryScape.** Zu prüfen bleibt, ob EntryScape das von rdflib kompakt serialisierte JSON-LD mit den Platzhaltern `_:dataset` und `_:dist` akzeptiert. Vorschlag: Test mit einer Beispieldatei bei der Abnahme des Builds.
2. **Serialisierung der Blank Nodes.** Ungetestet ist, ob rdflib die Platzhalter-IDs im JSON-LD unverändert schreibt oder die Distribution in das Dataset einbettet. Der Build sichert das mit einem Test ab (Abschnitt 12).
3. **Verknüpfung bei getrenntem Import.** Mit `--split` stehen Dataset und Distribution in zwei Dateien, die Platzhalter `_:dist` sind nicht verbunden (siehe 1.2). Zu klären ist, wie der Import die URI der Distribution in das Dataset einsetzt (zuerst Distribution importieren, dann Dataset mit der erhaltenen URI) oder ob die Verknüpfung in EntryScape erfolgt.
4. **Einzelne Distribution.** Es gibt keinen direkten Download, Kunden gelangen nur auf die Shop-Seite (Abschnitt 4.2). Das ist ein Hinweis und keine offene Entscheidung.

### 9.3 Beobachtungen zur Datenqualität der Beispiele

- **Fehlerhafte oder veraltete `@codeList`-Verweise.** Beide Beispieldateien sind betroffen, die Befunde sind identisch. Die Pipeline wertet nur `@codeListValue` aus (siehe 3.4). Die Verweise haben deshalb keinen Einfluss auf das Ergebnis.

  | Element | Befund | Verweis (gekürzt) | Im Mapping verwendet |
  |---|---|---|---|
  | `CI_RoleCode` | Doppelpunkt fehlt (`http//`), 3 von 4 Vorkommen (`mdb:contact`, Owner, Distributor) | `http//standards.iso.org/iso/19115/…` | Ja (Rolle `owner` und `publisher`), Verweis wird normalisiert |
  | `MD_MaintenanceFrequencyCode` | alte ISO-19139-Liste | `…/ISO_19139_Schemas/…/ML_gmxCodelists.xml` | Ja (`dct:accrualPeriodicity`) |
  | `MD_RestrictionCode` | alte ISO-19139-Liste | `…/iso/19139/resources/gmxCodelists.xml` | Nein |
  | `CI_PresentationFormCode` | alte ISO-19139-Liste | `…/ISO_19139_Schemas/…/ML_gmxCodelists.xml` | Nein |
  | `MD_KeywordTypeCode` | alte 19139-Liste (2005) | `http://www.isotc211.org/2005/resources/codeList.xml` | Nein |
  | `LanguageCode` | ISO 639-2 statt ISO-19115-Liste (kein Fehler) | `http://www.loc.gov/standards/iso639-2/` | Ja (`dct:language`) |

  Alle übrigen Codelisten verweisen korrekt auf `http://standards.iso.org/iso/19115/resources/Codelists/cat/codelists.xml` (Datumstyp, Zeichensatz, Telefontyp, Status, Scope, Geometrietyp, Darstellungsart).
- Das Schlagwort `opendata.swiss` steht nur in BIENSTAO_DS und fehlt in EMGEZHRD_DS.
- Der Pfad `//mdb:distributionInfo//cit:CI_OnlineResource` aus der ursprünglichen Tabelle trifft zusätzlich die Webseite des Distributors (`https://geoportal.lu.ch`) und ist deshalb auf `mrd:transferOptions/…/mrd:onLine` einzuschränken.
- `cat:versionDate` ist in beiden Dateien identisch mit dem Revisionsdatum der Metadaten in `mdb:dateInfo` (EMGEZHRD_DS: 2025-09-03, BIENSTAO_DS: 2026-05-22).

## 10. Verbesserungsvorschläge für Geopard

Dieser Abschnitt sammelt Punkte, die in den **Quelldaten** (Export aus Geopard bzw. geocat) verbessert werden könnten. Die Pipeline fängt die meisten Punkte ab (siehe Abschnitte 3, 4 und 6). Mit besseren Quelldaten würden aber weniger Sonderregeln, Fallbacks und Warnungen nötig.

Grundlage sind die zwei Beispieldateien `EMGEZHRD_DS.xml` und `BIENSTAO_DS_formatiert.xml`. Die Vorschläge sind **nicht** darauf geprüft, ob sie sich in Geopard konfigurieren lassen.

### 10.1 Technische Korrekturen am Export

| Nr. | Thema | Befund in den Beispielen | Vorschlag | Wirkung auf die Pipeline |
|---|---|---|---|---|
| 1 | Doppelpunkt in `@codeList` | Bei `cit:CI_RoleCode` fehlt der Doppelpunkt (`http//standards.iso.org/…`). Betroffen sind `mdb:contact`, der Owner und der Distributor (3 von 4 Vorkommen). Der Publisher ist korrekt | `http://` schreiben | Die Pipeline ergänzt den Doppelpunkt (Abschnitt 3.4). Mit korrektem Export entfällt die Normalisierung |
| 2 | Veraltete ISO-19139-Listen | `MD_MaintenanceFrequencyCode`, `MD_RestrictionCode`, `CI_PresentationFormCode` und `MD_KeywordTypeCode` verweisen auf 19139-Listen (Tabelle in 9.3) | Verweis auf die ISO-19115-Liste setzen, wie sie in denselben Dateien bei anderen Codelisten steht: `http://standards.iso.org/iso/19115/resources/Codelists/cat/codelists.xml#<Elementname>` | Keine. Es wird nur `@codeListValue` gelesen |
| 3 | Sprachcodes (ISO 639) | `lan:LanguageCode` verwendet ISO 639-2 mit Verweis auf `http://www.loc.gov/standards/iso639-2/`, z. B. `ger`. Die EU-Sprachliste verwendet andere Codes (`DEU`) | Prüfen, ob ein Code aus einer anderen ISO-639-Variante ausgegeben werden kann, der direkt der EU-Liste entspricht. Falls nicht, ist die Tabelle `language_mapping.csv` weiterhin nötig. Das ist kein Fehler im Export und daher eine Option, keine Pflicht | Die Zuordnung `ger` zu `DEU` ist in `language_mapping.csv` abgedeckt |
| 4 | Dateiformat der Metadaten | In `EMGEZHRD_DS.xml` waren am 2026-11-24 drei Tags falsch benannt (Zeilen 92, 328, 899). Das waren Fehler in der Beispieldatei, nicht im Export | Bei neuen Exports die Wohlgeformtheit mit einem XML-Parser prüfen | Die Pipeline bricht bei nicht wohlgeformtem XML ab |

### 10.2 Inhaltliche Lücken, die DCAT-Felder betreffen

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
| 20 | `dct:description` | Die Beschreibung enthält die HTML-Zeichenfolge `&nbsp;` als Text (in `ISARIPTA_DS` und `LRIWALDX_DS`). Metadaten-Felder sind Klartext, die Zeichenfolge erscheint unverändert im DCAT-Output | Keine HTML-Entitäten in Freitexte schreiben. Bis dahin ersetzt die Pipeline `&nbsp;` durch ein Leerzeichen (siehe 4.1) |

### 10.3 Distribution

| Nr. | DCAT-Feld | Befund in den Beispielen | Vorschlag |
|---|---|---|---|
| 15 | `dcat:accessURL`, `dcat:downloadURL` | Es gibt nur einen Link zur Shop-Seite (`WWW:DOWNLOAD-APP`). Er ist kein direkter Download. Die drei Formate (gdb, shp, gpkg) sind keinem Link zugeordnet | Pro Format eine eigene Online-Ressource mit direktem Download-Link ausgeben, mit eindeutigem Protokoll. Dann kann die Pipeline pro Format eine Distribution erzeugen |
| 16 | `dct:format` | Die Formate sind Freitext («ESRI Shapefile (.shp)») mit leerer Version (`cit:edition`). Dateityp-Code oder Media Type fehlen (Media Type wird nicht gemappt) | Formatnamen vereinheitlichen. Falls möglich einen Dateityp-Code angeben |
| 17 | `dcat:byteSize`, `dct:modified` | Keine Angaben zu Grösse und Änderungsdatum der Distribution | Falls verfügbar ausgeben |
| 18 | `dct:issued` der Distribution | Keine Quelle. Als Ersatz dient `cat:versionDate` | Siehe Nr. 7 |

### 10.4 Weitere Hinweise

- `cat:versionDate` entspricht in beiden Beispielen dem Revisionsdatum der Metadaten. Wenn das Datum der letzten Datenänderung ausgegeben wird (Nr. 7), kann diese Annahme entfallen.
- Die Vorschläge Nr. 1 und 2 sind rein technisch und haben keinen Einfluss auf das Ergebnis. Die Vorschläge Nr. 5 bis 8 und 15 würden die Qualität der DCAT-Ausgabe am meisten verbessern, weil sie heute durch Fallbacks oder gar nicht abgedeckt sind.

## 11. Quellen

- DCAT-AP CH 3.0.0: https://dcat-ap.ch/releases/v3/3.0.0.html
- Lizenzen: https://dcat-ap.ch/vocabulary/licenses/20240716.html
- EU Frequency: https://publications.europa.eu/resource/authority/frequency
- EU Data Theme: https://publications.europa.eu/resource/authority/data-theme
- EU File Type: https://publications.europa.eu/resource/authority/file-type
- EU Language: https://publications.europa.eu/resource/authority/language
- eCH-0271, Anhang J (Mapping-Tabelle): https://www.ech.ch/sites/default/files/imce/eCH-Dossier/eCH-Dossier_PDF_Publikationen/Hauptdokument/STAN_d_REP_2025-01-21_eCH-0271_V1.0.0_Profil%20f%C3%BCr%20Geometadaten.pdf
- Handbuch opendata.swiss (veraltet, DCAT-AP CH v2): https://handbook.opendata.swiss/de/content/glossar/bibliothek/dcat-ap-ch.html

## 12. Umfang des Builds

Gemäss Aufgabenstellung ("Erwartung von Build") liefert der Build:

- eine vollständige Pipeline, die als CLI-Tool und als Python-Modul verwendbar ist (Parameter: Eingabe, `--ttl`, `--rdfxml`, `--split`, `--output-dir`, `--log-file`);
- Tests der Pipeline, mindestens: XPath-Extraktion für beide Beispieldateien, alle Mapping-Tabellen inklusive Warnung bei unbekanntem Wert, Slug-Auflösung, Verhalten bei fehlerhafter Datei, Ausgabe der drei Formate, Blank-Node-Platzhalter im kompakten JSON-LD sowie `--split` (Dateinamen, Unterordner `split`, Inhalt beider Dateien, keine Dateien ohne `--split`);
- ein einfaches Airflow-Beispiel, das das Modul in einem DAG aufruft;
- eine `README.md` zur Verwendung (Englisch, ohne Emojis).
