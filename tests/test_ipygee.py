"""Test the ipygee package."""

from collections import OrderedDict

import ipyleaflet

from ipygee.map import Map


def test_ee_layers_update_map_layers():
    """Adding an EE layer entry keeps base and EE layers on the map."""
    map_widget = Map()
    ee_layer = ipyleaflet.TileLayer(name="EE layer")

    map_widget.EELayers = OrderedDict(
        {
            "EE layer": {
                "type": "Image",
                "object": object(),
                "visParams": {},
                "layer": ee_layer,
            }
        }
    )

    assert map_widget.layers[-1] is ee_layer
    assert sum(1 for layer in map_widget.layers if getattr(layer, "base", False)) == 1


def test_show_uses_collapsed_layers_control_by_default():
    """Layers control should be collapsed by default."""
    map_widget = Map()

    map_widget.show(layers_control=True, fullscreen=False)

    layers_controls = [
        control for control in map_widget.controls if isinstance(control, ipyleaflet.LayersControl)
    ]
    assert len(layers_controls) == 1
    assert layers_controls[0].collapsed is True


def test_show_accepts_layers_collapse_delay_option():
    """When requested, show should configure a collapse delay on layers control."""
    map_widget = Map()

    map_widget.show(layers_control=True, fullscreen=False, layers_collapse_delay_ms=1200)

    layers_controls = [
        control for control in map_widget.controls if isinstance(control, ipyleaflet.LayersControl)
    ]
    assert len(layers_controls) == 1
    assert getattr(layers_controls[0], "collapseDelay", None) == 1200
