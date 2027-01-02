# Charts

A `Chart` is an element, and its `ChartOptions` say what it shows. A series
says which kind it is by a name:

```sable
let chart = Chart(ChartOptions(series: [BasicSeriesOptions(kind: "line", data: [3, 5, 4])]))
assert(chart.seriesCount == 1)
```

A name that is no kind is no error. The series is held, and nothing is drawn.
`SeriesKinds.standard()` has these:

<!-- begin: series kinds -->

| Kind | Type |
|---|---|
| `line` | `Anbu.Charts.LineKind` |
| `area` | `Anbu.Charts.LineKind` |
| `bar` | `Anbu.Charts.BarKind` |
| `waterfall` | `Anbu.Charts.WaterfallKind` |
| `histogram` | `Anbu.Charts.HistogramKind` |
| `bellcurve` | `Anbu.Charts.BellCurveKind` |
| `scatter` | `Anbu.Charts.ScatterKind` |
| `bubble` | `Anbu.Charts.ScatterKind` |
| `heatmap` | `Anbu.Charts.HeatmapKind` |
| `boxplot` | `Anbu.Charts.BoxplotKind` |
| `errorbar` | `Anbu.Charts.ErrorBarKind` |
| `dumbbell` | `Anbu.Charts.DumbbellKind` |
| `lollipop` | `Anbu.Charts.DumbbellKind` |
| `bullet` | `Anbu.Charts.BulletKind` |
| `pictorialBar` | `Anbu.Charts.PictorialBarKind` |
| `xrange` | `Anbu.Charts.XRangeKind` |
| `custom` | `Anbu.Charts.CustomKind` |
| `gantt` | `Anbu.Charts.GanttKind` |
| `timeline` | `Anbu.Charts.TimelineKind` |
| `pie` | `Anbu.Charts.PieKind` |
| `rose` | `Anbu.Charts.PieKind` |
| `item` | `Anbu.Charts.ItemKind` |
| `funnel` | `Anbu.Charts.FunnelKind` |
| `pyramid` | `Anbu.Charts.FunnelKind` |
| `gauge` | `Anbu.Charts.GaugeKind` |
| `solidgauge` | `Anbu.Charts.GaugeKind` |
| `radar` | `Anbu.Charts.RadarKind` |
| `windbarb` | `Anbu.Charts.DirectionKind` |
| `vector` | `Anbu.Charts.DirectionKind` |
| `treemap` | `Anbu.Charts.TreemapKind` |
| `sunburst` | `Anbu.Charts.SunburstKind` |
| `tree` | `Anbu.Charts.TreeKind` |
| `organization` | `Anbu.Charts.OrganizationKind` |
| `packedBubble` | `Anbu.Charts.PackedBubbleKind` |
| `sankey` | `Anbu.Charts.SankeyKind` |
| `chord` | `Anbu.Charts.ChordKind` |
| `graph` | `Anbu.Charts.GraphKind` |
| `arcDiagram` | `Anbu.Charts.ArcDiagramKind` |
| `venn` | `Anbu.Charts.VennKind` |
| `euler` | `Anbu.Charts.VennKind` |
| `wordCloud` | `Anbu.Charts.WordCloudKind` |
| `themeRiver` | `Anbu.Charts.ThemeRiverKind` |
| `parallel` | `Anbu.Charts.ParallelKind` |
| `candlestick` | `Anbu.Charts.CandlestickKind` |
| `ohlc` | `Anbu.Charts.CandlestickKind` |
| `hollowcandlestick` | `Anbu.Charts.CandlestickKind` |
| `heikinashi` | `Anbu.Charts.CandlestickKind` |
| `hlc` | `Anbu.Charts.CandlestickKind` |
| `volume` | `Anbu.Charts.VolumeKind` |
| `flags` | `Anbu.Charts.FlagsKind` |
| `renko` | `Anbu.Charts.RenkoKind` |
| `pointandfigure` | `Anbu.Charts.PointAndFigureKind` |

<!-- end: series kinds -->

`GeoKinds.register(into:)`, of `Anbu.Charts.Geo`, adds the kinds of maps:

<!-- begin: map kinds -->

| Kind | Type |
|---|---|
| `map` | `Anbu.Charts.Geo.MapKind` |
| `mapPoint` | `Anbu.Charts.Geo.MapPointKind` |
| `mapBubble` | `Anbu.Charts.Geo.MapPointKind` |
| `mapLine` | `Anbu.Charts.Geo.MapLineKind` |
| `flow` | `Anbu.Charts.Geo.RouteKind` |
| `lines` | `Anbu.Charts.Geo.RouteKind` |

<!-- end: map kinds -->

The options that a kind reads are in the comment of its type, which is in
`src/Charts/` under the name after it. A kind of one's own is a type that
conforms to `SeriesKind`, registered in the `SeriesKinds` that the chart is
given.

## In markup

`ChartTypes.register(into:)` adds `<Chart>` and what is written inside it,
`<Series>`, `<XAxis>`, `<YAxis>`, `<Legend>` and `<ChartCalendar>`, to a
registry. `ControlTypes.registry()` does not have them, and
`ChartTypes.registry()` has them and nothing else.

```sable
import Anbu.Controls
import Anbu.Markup

var types = ControlTypes.registry()
ChartTypes.register(into: &types)
let made = MarkupTemplate.parse(#"""
    <Chart>
        <XAxis type="category" categories="Mon, Tue"/>
        <YAxis/>
        <Series kind="line" name="Load" data="3, 5"/>
    </Chart>
    """#, types: types).build()
let chart = made.roots[0] as! Chart
assert(chart.series(at: 0)!.values == [3, 5])
```

Options and markup go together by kind. Of the kinds that the markup has, the
chart has what is written and nothing else, and what is taken out of the markup
is taken out of the chart. Of the others it keeps what its options give: a
chart that was given its series and axes in code and has a `<Legend>` in markup
has all three.

What has no element, a title, a tooltip, a grid or a zoom, is bound as one
value of the program's, a `ChartOptions?`: `<Chart options=@given>`. It lies
under what is written inside the chart.

`loading` veils a chart while its data is on its way, as `showLoading()` does,
and `loadingText` says what the veil says: `<Chart loading=@isBusy>`. A series
with `visible="false"` starts hidden, and a click on its legend entry shows it.

## Themes

A `ChartTheme` is a palette, a background and an ink, given to a document as a
stylesheet. `ChartTheme.automatic()` is the light one, the dark one where the
platform prefers dark, and the high-contrast one where it prefers more
contrast or forces colors. It takes three themes of your own in their place, and a
selector where not every chart is to have them:

```sable
import Anbu
import Anbu.Styling

let document = Document(width: 200, height: 100)
document.load(ChartTheme.automatic())
let chart = Chart()
document.root.append(chart)
document.update()
assert(chart.color == ChartTheme.light.ink)
document.media.colorScheme = .Dark
document.update()
assert(chart.color == ChartTheme.dark.ink)
```

The `scoped` sheet of a theme is for the charts that have its name as a class,
so that one document can show several:

```sable
import Anbu

let document = Document(width: 200, height: 100)
document.load(ChartTheme.light.sheet + ChartTheme.dark.scoped)
let chart = Chart()
chart.addClass("dark")
document.root.append(chart)
document.update()
assert(chart.color == ChartTheme.dark.ink)
```

A theme sets the palette as `--chart-color-1`, `--chart-color-2` and on, which
a sheet of one's own can set too. The options' `color` goes before it.

## The toolbox and the timeline

`ChartToolbox` is four buttons for one chart: save its image, show its data,
restore its options and reset its zoom. It is an element, and is put where it
is wanted. It writes no file and shows no table: it raises an event with the
image or the table, and what is done with that is the program's. The first two
buttons are disabled while nothing hears their event.

```sable
import Anbu

let chart = Chart(ChartOptions(series: [BasicSeriesOptions(kind: "line", data: [1, 2])]))
let toolbox = ChartToolbox(for: chart)
var rows = 0
EventRouter.addHandler(ChartDataViewedEvent.self, on: toolbox) { _, event in
    rows = event.args.table.rowCount
}
assert(toolbox.saveButton.isDisabled && !toolbox.dataButton.isDisabled)
toolbox.dataButton.activate()
assert(rows == 2)
```

`ChartTimeline` applies a list of options to a chart in turn, with buttons to
go back, to play and pause, and to go on. While it plays it goes on a step each
`interval`, by its chart's clock. The series kind `timeline` is another thing:
it draws events along a line of time.

```sable
let chart = Chart()
let timeline = ChartTimeline(chart, steps: [
    ChartOptions(title: [TitleOptions(text: "2024")]),
    ChartOptions(title: [TitleOptions(text: "2025")]),
], labels: ["2024", "2025"])
timeline.next()
assert(timeline.index == 1 && chart.options.title![0].text == "2025")
```

Neither holds its chart, so a program keeps the chart, as a document that it is
in does.

## Where things are, and how long they take

What is a rectangle — a grid, a calendar, a matrix, parallel axes, a single
axis, a funnel — is placed by its `box`, and what is round — a polar plane, a
radar, a pie, a gauge, a sunburst, a radial tree — by its `circle`:

```sable
let grid = GridOptions(box: ChartBox(left: .Pixels(40), right: .Percent(5)))
let funnel = FunnelSeriesOptions(data: [3, 2, 1], box: ChartBox(right: .Pixels(10), width: .Percent(40)))
let pie = PieSeriesOptions(data: [3, 2], circle: ChartCircle(centerX: .Percent(25), innerRadius: .Percent(40)))
assert(grid.box!.left == .Pixels(40) && funnel.box!.right == .Pixels(10) && pie.circle!.outerRadius == none)
```

A length of time is a `Duration`. A point in time, such as a value on a time
axis or a `GanttTask`'s start, is a number: milliseconds since 1970.

```sable
let options = ChartOptions(tooltip: [TooltipOptions(showDelay: .milliseconds(100))], animation: AnimationOptions(duration: .seconds(0.3)))
assert(options.tooltip![0].delay == .milliseconds(100))
```

## Options as JSON

`ChartJson` writes a chart's options down and reads them, close to ECharts'
own `option`. Lengths of time are milliseconds there, so `"showDelay": 100` is
`Duration.milliseconds(100)`. A box's sides and a circle's center and radii are
among the fields of what they place: `"grid": [{"left": 40}]`. The format is
version 2. Version 1 had its times in seconds: it is read with a warning, and not
converted.
