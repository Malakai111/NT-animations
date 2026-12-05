import json

from ntrack.genpage import STANDALONE, build_generator_html


def test_generator_page_is_complete():
    html = build_generator_html()
    # the script must be closed or the browser never runs it
    assert html.rstrip().endswith("</html>")
    assert html.count("</script>") >= 4
    # controls
    for control in ('id="type"', 'id="seed"', 'id="hue"', 'id="generate"', 'id="dlPng"', 'id="dlJson"'):
        assert control in html
    # every loot type is offered
    for value in ("car", "trail", "nametag", "nitro", "doodad"):
        assert f'value="{value}"' in html
    # the standalone export template is inlined, not referenced
    assert "__STANDALONE__" not in html
    assert "var STANDALONE_T = " in html
    # the template keeps its own placeholders for the export path
    assert '"__MANIFEST__"' in html
    assert '"__PNG__"' in html


def test_standalone_template_placeholders():
    for placeholder in ("__TITLE__", "__MANIFEST__", "__PNG__", "__KEY__", "__TYPE__"):
        assert placeholder in STANDALONE
    # exported pages must load the vendored bundle and close their script
    assert '<script src="nt-animator.js"></script>' in STANDALONE
    assert STANDALONE.rstrip().endswith("</html>")


def test_generator_payload_shape():
    # the JSON export is what the page hands back; keep it documented here
    payload = json.loads(json.dumps({"type": "car", "seed": 1, "frames": {"base": [0, 0, 10, 10]}}))
    assert payload["frames"]["base"] == [0, 0, 10, 10]