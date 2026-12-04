// Port of draw-record.sb: the same screenful of controls recorded into the
// same shape of draw list, laid out as a .NET toolkit would lay it out —
// struct commands in a List<T> with its room reserved, the paths in two
// lists of their own, the paints, strokes, image handles and glyphs in
// pools, and the recorder reused between frames. An image is a handle into a
// table of decoded images, as Anbu's is, and the list holds each handle once.
//
// There is no Vixen original to port here: Vixen had no draw list, it drew
// straight through its renderer. This is the comparison AGENTS.md asks for
// all the same — the target is .NET at least, in time and in memory.
//
//     dotnet run -c Release draw-record.cs
//
// It is not built by this repository — Anbu depends on nothing but the
// Sable toolchain. It ports 'recordingAScreenful', the one of the three
// that is about the toolkit rather than about Sable.Drawing's canvas. What
// it prints is the time for one frame, the bytes a frame allocates
// (GC.GetAllocatedBytesForCurrentThread), and the check string, which must
// be the one the Sable benchmark prints.

using System.Diagnostics;
using System.Globalization;
using System.Numerics;
using System.Runtime.CompilerServices;

const int Rows = 40;

var glyphs = Label(12);
// The Sable benchmark adds the icon as a PNG, decoded once; .NET has no PNG
// codec of its own, so it is added decoded here. Neither is measured.
var images = new ImageTable();
images.Add(Icon(), "icon");
var icon = images.Handle("icon")!.Value;
var recorder = new DrawRecorder(new RectF(0, 0, 1280, 800));
recorder.Reserve(512);

// One frame recorded and forgotten, so that every buffer has its room: what
// a toolkit's recorder looks like from its second frame on.
Screenful(ref recorder, glyphs, icon);
var commands = recorder.Count;
recorder.Restart();

// Warm up, so that the methods are compiled before anything is measured.
for (var i = 0; i < 200; i++) {
    recorder.Restart();
    Screenful(ref recorder, glyphs, icon);
}

var before = GC.GetAllocatedBytesForCurrentThread();
recorder.Restart();
Screenful(ref recorder, glyphs, icon);
var perFrame = GC.GetAllocatedBytesForCurrentThread() - before;

var rounds = 20000;
var watch = Stopwatch.StartNew();
for (var i = 0; i < rounds; i++) {
    recorder.Restart();
    Screenful(ref recorder, glyphs, icon);
}
watch.Stop();

CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
var check = $"{commands} commands, {recorder.VerbCount} verbs, {recorder.PointCount} points";
Console.WriteLine($"{watch.Elapsed.TotalMicroseconds / rounds:F2} us a frame, allocations {perFrame} B a frame");
Console.WriteLine($"check: {check}");

static PositionedGlyph[] Label(int count) {
    var glyphs = new PositionedGlyph[count];
    for (var i = 0; i < count; i++) {
        glyphs[i] = new PositionedGlyph((uint)(i + 36), new Vector2(i * 7, 11));
    }

    return glyphs;
}

static Image Icon() {
    var pixels = new uint[12 * 12];
    for (var y = 0; y < 12; y++) {
        for (var x = 0; x < 12; x++) {
            pixels[y * 12 + x] = (x + y) % 2 == 0 ? 0xFFE65A46u : 0xFF283CA0u;
        }
    }

    return new Image(12, 12, pixels);
}

static void Screenful(ref DrawRecorder recorder, PositionedGlyph[] glyphs, ImageHandle icon) {
    var background = Paint.Solid(0xFF1E1E22);
    var border = Paint.Solid(0xFF3A3A42);
    var accent = Paint.Solid(0xFF3366FF);
    var ink = Paint.Solid(0xFFECECEC);
    var hairline = new Stroke(1);
    for (var row = 0; row < Rows; row++) {
        var y = row * 20f;
        recorder.PushClip(new RectF(0, y, 1280, 20));
        recorder.PushTransform(Matrix3x2.CreateTranslation(8, y + 2));
        recorder.FillRoundedRect(new RectF(0, 0, 1264, 16), 3, 3, background);
        recorder.StrokeRoundedRect(new RectF(0, 0, 1264, 16), 3, 3, hairline, border);
        recorder.DrawImage(icon, new RectF(2, 2, 12, 12));
        recorder.DrawGlyphs(glyphs, 1, 12, ink);
        recorder.FillRect(new RectF(1250, 4, 8, 8), accent);
        recorder.PopTransform();
        recorder.PopClip();
    }
}

readonly record struct RectF(float X, float Y, float Width, float Height) {
    public float MaxX => X + Width;
    public float MaxY => Y + Height;
    public bool IsEmpty => Width == 0 || Height == 0;

    public RectF? Intersection(RectF other) {
        var x = Math.Max(X, other.X);
        var y = Math.Max(Y, other.Y);
        var right = Math.Min(MaxX, other.MaxX);
        var bottom = Math.Min(MaxY, other.MaxY);
        return right <= x || bottom <= y ? null : new RectF(x, y, right - x, bottom - y);
    }
}

enum DrawVerb : byte { MoveTo, LineTo, QuadTo, CubicTo, Close }

enum DrawCommandKind : byte {
    FillPath, StrokePath, DrawGlyphs, DrawImage,
    PushClip, PopClip, PushLayer, PopLayer, PushTransform, PopTransform,
}

readonly record struct DrawSlice(int First, int Count);

readonly record struct DrawPath(DrawSlice Verbs, DrawSlice Points);

readonly record struct PositionedGlyph(uint Id, Vector2 Position);

// A paint: the colour inline, a gradient or a pattern by its index in a pool
// of its own, as a toolkit that cannot put one in a struct must.
readonly record struct Paint(byte Kind, uint Colour, int Index) {
    public static Paint Solid(uint colour) => new(0, colour, 0);
}

readonly record struct Stroke(float Width, float MiterLimit = 4, byte Cap = 0, byte Join = 0);

sealed class Image(int width, int height, uint[] pixels) {
    public int Width => width;
    public int Height => height;
    public uint[] Pixels => pixels;
}

// What a list records of an image: which, and its size.
readonly record struct ImageHandle(ulong Id, int Width, int Height);

// The images handles name, each decoded once; a back end resolves handles
// through it.
sealed class ImageTable {
    readonly Dictionary<ulong, Image> images = [];
    readonly Dictionary<string, ImageHandle> named = [];
    ulong next = 1;

    public ImageHandle Add(Image image, string name) {
        var handle = new ImageHandle(next++, image.Width, image.Height);
        images[handle.Id] = image;
        named[name] = handle;
        return handle;
    }

    public ImageHandle? Handle(string name) => named.TryGetValue(name, out var handle) ? handle : null;

    public Image? Image(ImageHandle handle) => images.GetValueOrDefault(handle.Id);
}

// C# has no union with payloads, so a command is one struct with the fields
// of every kind, which is what a .NET draw list does.
struct DrawCommand {
    public DrawCommandKind Kind;
    public DrawPath Path;
    public DrawSlice Glyphs;
    public int Paint;
    public int Stroke;
    public int Image;
    public ulong Font;
    public float Size;
    public float Opacity;
    public byte Rule;
    public byte Blend;
    public byte Filter;
    public RectF Source;
    public RectF Destination;
    public Matrix3x2 Transform;
}

sealed class DrawGeometry {
    public readonly List<DrawVerb> Verbs = [];
    public readonly List<Vector2> Points = [];

    public void Reserve(int verbs, int points) {
        Verbs.Capacity = verbs;
        Points.Capacity = points;
    }

    public void RemoveAll() {
        Verbs.Clear();
        Points.Clear();
    }

    public DrawPath End => new(new DrawSlice(Verbs.Count, 0), new DrawSlice(Points.Count, 0));

    public DrawPath Since(DrawPath mark) => new(
        new DrawSlice(mark.Verbs.First, Verbs.Count - mark.Verbs.First),
        new DrawSlice(mark.Points.First, Points.Count - mark.Points.First));

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public void MoveTo(Vector2 p) { Verbs.Add(DrawVerb.MoveTo); Points.Add(p); }

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public void LineTo(Vector2 p) { Verbs.Add(DrawVerb.LineTo); Points.Add(p); }

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public void CubicTo(Vector2 a, Vector2 b, Vector2 e) {
        Verbs.Add(DrawVerb.CubicTo);
        Points.Add(a);
        Points.Add(b);
        Points.Add(e);
    }

    public void Close() => Verbs.Add(DrawVerb.Close);

    public DrawPath AppendRect(RectF r) {
        var mark = End;
        MoveTo(new Vector2(r.X, r.Y));
        LineTo(new Vector2(r.MaxX, r.Y));
        LineTo(new Vector2(r.MaxX, r.MaxY));
        LineTo(new Vector2(r.X, r.MaxY));
        Close();
        return Since(mark);
    }

    public DrawPath AppendRoundedRect(RectF rect, float radiusX, float radiusY) {
        var rx = Math.Clamp(radiusX, 0, rect.Width / 2);
        var ry = Math.Clamp(radiusY, 0, rect.Height / 2);
        if (rx == 0 || ry == 0) {
            return AppendRect(rect);
        }

        const float Kappa = 0.5522847498f;
        var kx = rx * Kappa;
        var ky = ry * Kappa;
        float l = rect.X, t = rect.Y, r = rect.MaxX, b = rect.MaxY;
        var mark = End;
        MoveTo(new Vector2(l + rx, t));
        LineTo(new Vector2(r - rx, t));
        CubicTo(new Vector2(r - rx + kx, t), new Vector2(r, t + ry - ky), new Vector2(r, t + ry));
        LineTo(new Vector2(r, b - ry));
        CubicTo(new Vector2(r, b - ry + ky), new Vector2(r - rx + kx, b), new Vector2(r - rx, b));
        LineTo(new Vector2(l + rx, b));
        CubicTo(new Vector2(l + rx - kx, b), new Vector2(l, b - ry + ky), new Vector2(l, b - ry));
        LineTo(new Vector2(l, t + ry));
        CubicTo(new Vector2(l, t + ry - ky), new Vector2(l + rx - kx, t), new Vector2(l + rx, t));
        Close();
        return Since(mark);
    }

    public RectF Bounds(DrawPath path) {
        if (path.Points.Count == 0) {
            return default;
        }

        var first = Points[path.Points.First];
        float minX = first.X, minY = first.Y, maxX = first.X, maxY = first.Y;
        for (var i = path.Points.First + 1; i < path.Points.First + path.Points.Count; i++) {
            var p = Points[i];
            minX = Math.Min(minX, p.X);
            minY = Math.Min(minY, p.Y);
            maxX = Math.Max(maxX, p.X);
            maxY = Math.Max(maxY, p.Y);
        }

        return new RectF(minX, minY, maxX - minX, maxY - minY);
    }
}

sealed class DrawList {
    public readonly List<DrawCommand> Commands = [];
    public readonly List<RectF> Bounds = [];
    public readonly DrawGeometry Shapes = new();
    public readonly List<Paint> Paints = [];
    public readonly List<Stroke> Strokes = [];
    public readonly List<ImageHandle> Images = [];
    public readonly Dictionary<ImageHandle, int> ImageSlots = [];
    public readonly List<PositionedGlyph> Glyphs = [];

    public void Reserve(int commands, int verbs, int points) {
        Commands.Capacity = commands;
        Bounds.Capacity = commands;
        Paints.Capacity = commands;
        Shapes.Reserve(verbs, points);
    }

    public void RemoveAll() {
        Commands.Clear();
        Bounds.Clear();
        Shapes.RemoveAll();
        Paints.Clear();
        Strokes.Clear();
        Images.Clear();
        if (ImageSlots.Count > 0) {
            ImageSlots.Clear();
        }

        Glyphs.Clear();
    }
}

struct DrawRecorder(RectF surface) {
    readonly DrawList recorded = new();
    readonly List<Matrix3x2> transforms = [];
    readonly List<RectF?> clips = [];
    Matrix3x2 transform = Matrix3x2.Identity;
    RectF? clip = surface;

    public readonly int Count => recorded.Commands.Count;

    public readonly int VerbCount => recorded.Shapes.Verbs.Count;

    public readonly int PointCount => recorded.Shapes.Points.Count;

    public readonly void Reserve(int commands) => recorded.Reserve(commands, commands * 12, commands * 20);

    public void Restart() {
        recorded.RemoveAll();
        transforms.Clear();
        clips.Clear();
        transform = Matrix3x2.Identity;
        clip = surface;
    }

    public void FillRect(RectF rect, Paint paint) {
        var path = recorded.Shapes.AppendRect(rect);
        Append(new DrawCommand {
            Kind = DrawCommandKind.FillPath, Path = path, Paint = Intern(paint), Rule = 0,
        }, recorded.Shapes.Bounds(path));
    }

    public void FillRoundedRect(RectF rect, float radiusX, float radiusY, Paint paint) {
        var path = recorded.Shapes.AppendRoundedRect(rect, radiusX, radiusY);
        Append(new DrawCommand {
            Kind = DrawCommandKind.FillPath, Path = path, Paint = Intern(paint),
        }, recorded.Shapes.Bounds(path));
    }

    public void StrokeRoundedRect(RectF rect, float radiusX, float radiusY, Stroke stroke, Paint paint) {
        var path = recorded.Shapes.AppendRoundedRect(rect, radiusX, radiusY);
        var reach = stroke.Width / 2 * Math.Max(1, stroke.MiterLimit);
        Append(new DrawCommand {
            Kind = DrawCommandKind.StrokePath, Path = path, Paint = Intern(paint), Stroke = Intern(stroke),
        }, Outset(recorded.Shapes.Bounds(path), reach));
    }

    public void DrawImage(ImageHandle image, RectF destination) {
        Append(new DrawCommand {
            Kind = DrawCommandKind.DrawImage, Image = Intern(image),
            Source = new RectF(0, 0, image.Width, image.Height), Destination = destination, Opacity = 1, Filter = 0,
        }, destination);
    }

    public void DrawGlyphs(PositionedGlyph[] glyphs, ulong font, float size, Paint paint) {
        var first = recorded.Glyphs.Count;
        foreach (var glyph in glyphs) {
            recorded.Glyphs.Add(glyph);
        }

        var run = new DrawSlice(first, recorded.Glyphs.Count - first);
        Append(new DrawCommand {
            Kind = DrawCommandKind.DrawGlyphs, Glyphs = run, Font = font, Size = size, Paint = Intern(paint),
        }, RunBounds(run, size));
    }

    public void PushClip(RectF rect) {
        var path = recorded.Shapes.AppendRect(rect);
        Append(new DrawCommand { Kind = DrawCommandKind.PushClip, Path = path, Rule = 0, Blend = 0 }, default);
        clips.Add(clip);
        var cut = Outset(Device(recorded.Shapes.Bounds(path)), 1);
        clip = clip is { } bounds ? cut.Intersection(bounds) : cut;
    }

    public void PopClip() {
        clip = clips[^1];
        clips.RemoveAt(clips.Count - 1);
        Append(new DrawCommand { Kind = DrawCommandKind.PopClip }, default);
    }

    public void PushTransform(Matrix3x2 matrix) {
        Append(new DrawCommand { Kind = DrawCommandKind.PushTransform, Transform = matrix }, default);
        transforms.Add(transform);
        transform = matrix * transform;
    }

    public void PopTransform() {
        transform = transforms[^1];
        transforms.RemoveAt(transforms.Count - 1);
        Append(new DrawCommand { Kind = DrawCommandKind.PopTransform }, default);
    }

    readonly void Append(DrawCommand command, RectF local) {
        recorded.Commands.Add(command);
        var state = command.Kind is DrawCommandKind.PushClip or DrawCommandKind.PopClip
            or DrawCommandKind.PushLayer or DrawCommandKind.PopLayer
            or DrawCommandKind.PushTransform or DrawCommandKind.PopTransform;
        recorded.Bounds.Add(state ? default : Covered(local));
    }

    readonly RectF Covered(RectF local) {
        if (local.IsEmpty) {
            return default;
        }

        var device = Outset(Device(local), 1);
        if (clip is { } bounds) {
            return device.Intersection(bounds) ?? default;
        }

        return device;
    }

    readonly RectF Device(RectF rect) {
        if (transform.IsIdentity) {
            return rect;
        }

        var a = Vector2.Transform(new Vector2(rect.X, rect.Y), transform);
        var b = Vector2.Transform(new Vector2(rect.MaxX, rect.Y), transform);
        var c = Vector2.Transform(new Vector2(rect.MaxX, rect.MaxY), transform);
        var d = Vector2.Transform(new Vector2(rect.X, rect.MaxY), transform);
        var minX = Math.Min(Math.Min(a.X, b.X), Math.Min(c.X, d.X));
        var minY = Math.Min(Math.Min(a.Y, b.Y), Math.Min(c.Y, d.Y));
        var maxX = Math.Max(Math.Max(a.X, b.X), Math.Max(c.X, d.X));
        var maxY = Math.Max(Math.Max(a.Y, b.Y), Math.Max(c.Y, d.Y));
        return new RectF(minX, minY, maxX - minX, maxY - minY);
    }

    readonly RectF RunBounds(DrawSlice run, float size) {
        if (run.Count == 0 || size <= 0) {
            return default;
        }

        var first = recorded.Glyphs[run.First].Position;
        float minX = first.X, minY = first.Y, maxX = first.X, maxY = first.Y;
        for (var i = run.First + 1; i < run.First + run.Count; i++) {
            var at = recorded.Glyphs[i].Position;
            minX = Math.Min(minX, at.X);
            minY = Math.Min(minY, at.Y);
            maxX = Math.Max(maxX, at.X);
            maxY = Math.Max(maxY, at.Y);
        }

        return new RectF(minX - size, minY - size, maxX - minX + 2 * size, maxY - minY + 1.5f * size);
    }

    readonly int Intern(Paint paint) {
        var last = recorded.Paints.Count - 1;
        if (last >= 0 && recorded.Paints[last] == paint) {
            return last;
        }

        recorded.Paints.Add(paint);
        return recorded.Paints.Count - 1;
    }

    // Each handle once: the last one, or the slot of one seen before, which
    // is kept from the second image on.
    readonly int Intern(ImageHandle image) {
        var count = recorded.Images.Count;
        if (count > 0 && recorded.Images[count - 1] == image) {
            return count - 1;
        }

        if (count > 1 && recorded.ImageSlots.TryGetValue(image, out var slot)) {
            return slot;
        }

        recorded.Images.Add(image);
        if (count == 1) {
            recorded.ImageSlots[recorded.Images[0]] = 0;
        }

        if (count > 0) {
            recorded.ImageSlots[image] = count;
        }

        return count;
    }

    readonly int Intern(Stroke stroke) {
        var last = recorded.Strokes.Count - 1;
        if (last >= 0 && recorded.Strokes[last] == stroke) {
            return last;
        }

        recorded.Strokes.Add(stroke);
        return recorded.Strokes.Count - 1;
    }

    static RectF Outset(RectF rect, float amount) =>
        new(rect.X - amount, rect.Y - amount, rect.Width + 2 * amount, rect.Height + 2 * amount);
}
