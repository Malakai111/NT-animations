from ntrack.carpreview import CarDataError
from ntrack.racepage import build_race_html, pick_cars
from ntrack.track import generate_track


def test_pick_cars_is_deterministic():
    a = pick_cars(5, "NEON")
    b = pick_cars(5, "NEON")
    assert a == b
    assert len(a) == 5
    assert len(set(a)) == 5


def test_race_page_contents():
    layout = generate_track(seed="NEON", lane_count=4)
    keys = pick_cars(3, "NEON")
    html = build_race_html(layout, keys)

    assert html.rstrip().endswith("</html>")
    assert "nt-animator.js" in html
    assert "window.NT_ANIMATOR" in html
    assert '"segments"' in html
    assert '"cars":{"' in html.replace(" ", "")
    for key in keys:
        assert f'"cars/{key}"' in html.replace(" ", "")
        assert "data:image/png;base64," in html
    # the race loop and HUD are present
    assert "requestAnimationFrame" in html
    assert "buildSlices" in html
    assert "SPEED" in html


def test_race_page_requires_cars():
    layout = generate_track(seed="NEON")
    try:
        build_race_html(layout, [])
    except CarDataError:
        return
    raise AssertionError("expected CarDataError")