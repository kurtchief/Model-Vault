import pytest
from PIL import Image, ImageDraw

from meshory.mesh import Cancelled
from meshory.raster_vector import raster_to_svg
from meshory.svg_extrude import _contour_depths, normalized_polygons


def image_file(path, draw):
    image = Image.new("RGBA", (48, 40), "white")
    draw(ImageDraw.Draw(image))
    image.save(path, format="PNG")
    return path


def run(path, output, recipe=None, cancelled=lambda: False):
    return raster_to_svg(path, output, recipe or {}, lambda _: None, cancelled)


def test_vectorizes_ring_as_contours_with_a_through_hole(tmp_path):
    source = image_file(tmp_path / "ring.png", lambda draw: (
        draw.rectangle((4, 4, 43, 35), fill="black"),
        draw.rectangle((14, 12, 33, 27), fill="white"),
    ))
    output = tmp_path / "ring.svg"
    report = run(source, output)
    polygons = normalized_polygons(output, 40, lambda: False)
    _, depths = _contour_depths(polygons)
    assert report["contours"] == 2 and report["holes"] == 1
    assert depths.count(1) == 1
    assert output.read_bytes().startswith(b"<?xml")


def test_filters_small_noise_and_output_is_reproducible(tmp_path):
    def draw(canvas):
        canvas.rectangle((4, 4, 30, 30), fill="black")
        canvas.point((40, 5), fill="black")

    source = image_file(tmp_path / "noise.png", draw)
    first, second = tmp_path / "first.svg", tmp_path / "second.svg"
    report = run(source, first, {"min_area_px": 2, "simplify_px": 0})
    run(source, second, {"min_area_px": 2, "simplify_px": 0})
    assert report["contours"] == 1
    assert first.read_bytes() == second.read_bytes()


def test_rejects_diagonal_touch_and_respects_complexity_limits(tmp_path):
    diagonal = Image.new("L", (8, 8), 255)
    diagonal.putpixel((2, 2), 0)
    diagonal.putpixel((3, 3), 0)
    source = tmp_path / "diagonal.png"
    diagonal.save(source)
    with pytest.raises(ValueError, match="diagonally touching"):
        run(source, tmp_path / "diagonal.svg", {"min_area_px": 1})

    many = Image.new("L", (128, 128), 255)
    for y in range(1, 120, 8):
        for x in range(1, 120, 8):
            many.putpixel((x, y), 0)
    many_path = tmp_path / "many.png"
    many.save(many_path)
    with pytest.raises(ValueError, match="more than 16 contours"):
        run(many_path, tmp_path / "many.svg", {"min_area_px": 1})


def test_cancellation_does_not_publish_partial_svg(tmp_path):
    source = image_file(tmp_path / "cancel.png", lambda draw: draw.rectangle((4, 4, 35, 30), fill="black"))
    destination = tmp_path / "cancel.svg"
    with pytest.raises(Cancelled):
        run(source, destination, cancelled=lambda: True)
    assert not destination.exists()


def test_cancellation_during_large_component_walk_does_not_publish(tmp_path):
    source = tmp_path / "cancel-walk.png"
    Image.new("L", (256, 256), 0).save(source)
    calls = 0

    def cancelled():
        nonlocal calls
        calls += 1
        return calls > 2

    destination = tmp_path / "cancel-walk.svg"
    with pytest.raises(Cancelled):
        run(source, destination, cancelled=cancelled)
    assert not destination.exists()


def test_rejects_raster_with_unbounded_boundary_complexity(tmp_path):
    source = tmp_path / "checkerboard.png"
    image = Image.new("L", (256, 256), 255)
    pixels = image.load()
    for y in range(256):
        for x in range(256):
            if (x + y) % 2 == 0:
                pixels[x, y] = 0
    image.save(source)
    with pytest.raises(ValueError, match="edge limit"):
        run(source, tmp_path / "checkerboard.svg", {"min_area_px": 1})


def test_recipe_rejects_out_of_range_values(tmp_path):
    source = image_file(tmp_path / "valid.png", lambda draw: draw.rectangle((2, 2, 20, 20), fill="black"))
    with pytest.raises(Exception):
        run(source, tmp_path / "bad.svg", {"threshold": 255})


def test_large_raster_is_downsampled_to_documented_working_bound(tmp_path):
    source = tmp_path / "large.png"
    Image.new("L", (2048, 1536), 0).save(source)
    report = run(source, tmp_path / "large.svg", {"simplify_px": 0})
    assert report["source_dimensions_px"] == [2048, 1536]
    assert report["dimensions_px"] == [1024, 768]
    assert report["vertices"] == 4
