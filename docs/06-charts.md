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
