# Mapping der Felder

Die XPaths sind verkürzt. Die vollständigen Pfade stehen in `field_mappings.xlsx`.

## dcat:Dataset

| DCAT | Verpflichtung | Quelle in eCH-0271 | Regel |
|---|---|---|---|
| `dct:title` | mandatory | `mri:citation//cit:title` | Sprach-Tag aus Locale |
| `dct:description` | mandatory | `mri:abstract`, ergänzt um `mri:purpose` | Sprach-Tag aus Locale. **Entscheid**: Ist `mri:purpose` vorhanden und nicht leer, wird sein Text an den Text von `mri:abstract` **angehängt**, getrennt durch eine Leerzeile (`\n\n`). Grund: Geopard teilt die Beschreibung heute auf die beiden Felder auf. Der Text von `mri:purpose` wird in derselben Sprache gelesen (`#DE` zu `@de`). Fehlt `mri:purpose`, bleibt es beim Text von `mri:abstract`. Es entsteht ein einziges `dct:description` je Sprache |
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

## dcat:Distribution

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