# Reading files

What a reader of outside data does with text that is damaged, and how large
what it makes of it may get.

## Damage

There is one rule for each kind of reader:

- **A reader of a file throws.** Data, settings and pictures are whole or they
  are not: part of a table would look like a small table, and an empty key map
  would say that the user had bound nothing. The error says where, by line and
  column, wherever the text has a place to name. Nothing is changed by a read
  that throws.
- **A reader of a sheet or a document goes on.** One mistake in a stylesheet or
  in markup is no reason to show nothing: what cannot be read is left out, and
  a diagnostic says what, why and where.
- **A reader of one short text that a person types answers with an optional:** a
  number, a color, a key chord.

What a file holds that is read well but has no meaning here, as a key chord for
a key there is not, is left out and named in the answer.

| Reader | Damage is | It says |
|---|---|---|
| `ChartJson.read` | thrown, `ChartJsonError` | line and column, or the path of the member |
| `ChartData.json` | thrown, `ChartJsonError` | line and column of JSON that is broken; the item that is no row of a table |
| `ChartData.csv` | thrown, `CsvError` | line and column |
| `GeoJson.read`, `TopoJson.read` | thrown, `GeoError` | line and column of JSON that is broken; what is wrong with a map that is not one |
| `DockLayout.load` | thrown, `YamlError` | line and column |
| `KeyMapYaml.read`, `readPreset` | thrown, `KeyMapYamlError`, for an empty name of a preset too | line and column; the commands left out are the answer |
| `ImageTable.add` | thrown, `ImageError` | the kind of mistake; line and column of an SVG |
| `MarkupTemplate.parse` | kept as `diagnostics` | line, column and a code |
| `SelectorParser.parse` | kept as `diagnostics` | line, column and a code |
| `Document.load` of a sheet | kept as `document.styles.diagnostics` | the text, its offset in bytes, and a code where it is no ACSS |

## Limits

A limit is there so that a small text cannot make something of any size, or
nest so deep that reading it runs out of stack. What is past one is damage, and
told as damage is, unless the table says otherwise.

| Reader | Depth | Size |
|---|---|---|
| ACSS | brackets 64 (`AcssTokenizer.deepest`), layers 64 (`CascadeLayers.maximumDepth`) | the text a `var()` is written out to, 65,536 bytes (`VarSubstitution.maximumLength`) |
| selectors | 32 (`SelectorParser.maximumDepth`) | none |
| AXML | elements 256 (`AxmlParser.deepest`), interpolations 64 | none |
| Markdown | 100 to read, 40 to show; deeper blocks are shown at that depth | none |
| snippets | 500 | 1,000,000 steps of a transform (`CodeSnippetTransform.stepLimit`) |
| JSON: `ChartJson`, `ChartData.json`, `GeoJson`, `TopoJson` | 512, the toolchain's | `ChartData`: 1,000,000 cells filled in for short rows (`ChartData.mostFilled`; the rows left out are counted, `leftOutRows`). `ChartJson`: 10,000 warnings (`ChartJson.mostWarnings`; one more counts the others), each path with at most 200 bytes of a key; 1,000,000 values read again for dimensions that name one key with other types or categories, past which the text is refused. `TopoJson`: 16 positions made for each one read, or 100,000 |
| CSV: `ChartData.csv` | does not nest | the same 1,000,000 cells |
| YAML: `DockLayout`, `KeyMapYaml` | 256, the toolchain's | 100,000 nodes from aliases, the toolchain's |
| images: `ImageTable.add` | an SVG's, the toolchain's | 16,384 pixels a side and 268,435,456 bytes of pixels, unless `ImageTable.limits` says otherwise |
| fonts | - | none of Anbu's own |
| messages of a preview and of `anbu lsp` | - | 268,435,456 bytes; the headers 8,192 |
| terminal output: `TerminalScreen` | - | a control string 1,048,576 bytes (`TerminalParser.stringLimit`), and what is past that is dropped, as a terminal does |

Where a reader has none, the text is the program's own to bound: ask the size of
a file before reading it.
