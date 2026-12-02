"""Display an interactive Map for Google Earth Engine using ipyleaflet."""

import re
from collections import OrderedDict
from copy import copy

import ee
import ipyleaflet
from IPython.display import Javascript, display
from ipywidgets import Layout
from traitlets import Dict, Int, observe

from .maptools import getBounds, getImageTile, getZoom, inverseCoordinates

ZOOM_SCALES = {
    0: 156543,
    1: 78271,
    2: 39135,
    3: 19567,
    4: 9783,
    5: 4891,
    6: 2445,
    7: 1222,
    8: 611,
    9: 305,
    10: 152,
    11: 76,
    12: 38,
    13: 19,
    14: 9,
    15: 5,
    16: 2,
    17: 1,
    18: 0.5,
    19: 0.3,
    20: 0.15,
    21: 0.07,
    22: 0.03,
}


class _LayersControlWithDelay(ipyleaflet.LayersControl):
    """LayersControl extension exposing Leaflet's collapseDelay option."""

    collapseDelay = Int(0).tag(sync=True, o=True)


class Map(ipyleaflet.Map):
    """Interactive Map for Google Earth Engine using ipyleaflet."""

    EELayers = Dict(default_value=OrderedDict())

    def __init__(
        self,
        center: list | tuple = (0, 0),
        zoom: int = 2,
        scroll_wheel_zoom: bool = True,
        max_zoom: int = 22,
        width: str | None = None,
        height: str | None = None,
    ):
        """Initialize the interactive map."""
        # Change defaults
        super(Map, self).__init__(
            center=center, zoom=zoom, scroll_wheel_zoom=scroll_wheel_zoom, max_zoom=max_zoom
        )
        self.is_shown = False

        # Width and Height
        self.width = width
        self.height = height
        self.setDimensions(self.width, self.height)

        # create EELayers
        self.EELayers = OrderedDict()

    def _add_EELayer(self, name: str, data: dict):
        """Add a pair of name, data to EELayers.

        Data must be:

        - type: str
        - object: ee object
        - visParams: dict
        - layer: ipyleaflet layer
        """
        copyEELayers = copy(self.EELayers)
        copyEELayers[name] = data
        self.EELayers = copyEELayers

    def _remove_EELayer(self, name: str):
        """Remove layer from EELayers."""
        copyEELayers = copy(self.EELayers)
        if name in copyEELayers:
            copyEELayers.pop(name)
        self.EELayers = copyEELayers

    def addBasemap(self, name: str, url: str, **kwargs):
        """Add a basemap with the given URL.

        Args:
            name (str): The name of the basemap.
            url (str): The URL template for the basemap tiles.
            **kwargs: Additional keyword arguments to pass to the TileLayer.
        """
        layer = ipyleaflet.TileLayer(url=url, name=name, base=True, **kwargs)
        self.add_layer(layer)

    def setDimensions(
        self,
        width: int | float | str | None = None,
        height: int | float | str | None = None,
    ):
        """Set the dimensions for the map.

        Args:
            width (int | None): The width of the map. Can be an integer (pixels) or a string with units.
            height (int | None): The height of the map. Can be an integer (pixels) or a string with units.
        """

        def check(value: int | float | str | None, t: str) -> str | None:
            if value is None:
                return value
            if isinstance(value, (int, float)):
                return "{}px".format(value)
            elif isinstance(value, (str,)):
                search = re.search(r"(\d+)", value)
                if search is None:
                    return None
                intvalue = search.group(1)
                units = value.split(intvalue)[1]
                if units == "%":
                    if t == "width":
                        return "{}%".format(intvalue)
                    else:
                        return None
                else:
                    return "{}px".format(intvalue)
            else:
                msg = "parameter {} of setDimensions must be int or str"
                raise ValueError(msg.format(t))

        self.layout = Layout(width=check(width, "width"), height=check(height, "height"))

    def moveLayer(self, layer_name: str, position: int):
        """Move one step up a layer.

        Args:
            layer_name (str): The name of the layer to move.
            position (int): The new position index for the layer.
        """
        names = list(self.EELayers.keys())
        values = list(self.EELayers.values())

        if position < 0 or position >= len(names):
            return

        if layer_name in names:  # if layer exists
            # index and value of layer to move_layer
            actual_index = names.index(layer_name)
            iname_before = names[position]
            ival_before = values[position]
            # Change order
            # set layer and value in the new index
            names[position] = layer_name
            values[position] = values[actual_index]
            # set replaced layer and its value in the index of moving layer
            names[actual_index] = iname_before
            values[actual_index] = ival_before
            newlayers = OrderedDict(zip(names, values))
            self.EELayers = newlayers

    @observe("EELayers")
    def _ob_EELayers(self, change: dict):
        new = change["new"]
        proxy_layers = [
            layer for layer in getattr(self, "layers", ()) if getattr(layer, "base", False)
        ]

        for val in new.values():
            layer = val["layer"]
            proxy_layers.append(layer)

        self.layers = tuple(proxy_layers)

    @property
    def addedImages(self):
        """Return a list of added image layers."""
        return [self.EELayers[key] for key, val in self.EELayers.items() if val["type"] == "Image"]

    @property
    def addedGeometries(self):
        """Return a list of added geometry layers."""
        return [
            self.EELayers[key] for key, val in self.EELayers.items() if val["type"] == "Geometry"
        ]

    def show(
        self,
        layers_control: bool = True,
        fullscreen: bool = True,
        layers_collapse_delay_ms: int | None = None,
    ):
        """Show the Map on the Notebook.

        Args:
            layers_control (bool): Whether to show the layer control.
            fullscreen (bool): Whether to show the fullscreen control.
            layers_collapse_delay_ms (int | None): Delay before collapsing the layers control when collapsed=True.
        """
        delay_ms = max(0, int(layers_collapse_delay_ms or 0))
        if not self.is_shown:
            if layers_control:
                if delay_ms > 0:
                    lc = _LayersControlWithDelay(collapsed=True, collapseDelay=delay_ms)
                else:
                    lc = ipyleaflet.LayersControl(collapsed=True)
                self.add_control(lc)
            if fullscreen:
                # Control
                full_control = ipyleaflet.FullScreenControl()
                self.add_control(full_control)

        self.is_shown = True
        # Start with crosshair cursor
        self.default_style = {"cursor": "crosshair"}
        display(self)
        if delay_ms > 0:
            self._apply_layers_delay_fallback(delay_ms)

    def _apply_layers_delay_fallback(self, delay_ms: int) -> None:
        """Fallback for frontends where Leaflet does not support collapseDelay."""
        script = (
            """
        (function(delayMs) {
            if (window.L && window.L.Control && window.L.Control.Layers) {
                var options = window.L.Control.Layers.prototype.options || {};
                if (Object.prototype.hasOwnProperty.call(options, "collapseDelay")) {
                    return;
                }
            }

            var patch = function(controlEl) {
                if (!controlEl || controlEl.__ipygeeDelayPatched) {
                    return;
                }
                controlEl.__ipygeeDelayPatched = true;
                var timeoutId = null;

                controlEl.addEventListener("mouseenter", function() {
                    if (timeoutId) {
                        clearTimeout(timeoutId);
                        timeoutId = null;
                    }
                    controlEl.classList.add("leaflet-control-layers-expanded");
                }, true);

                controlEl.addEventListener("mouseleave", function(event) {
                    event.stopImmediatePropagation();
                    if (timeoutId) {
                        clearTimeout(timeoutId);
                    }
                    timeoutId = window.setTimeout(function() {
                        controlEl.classList.remove("leaflet-control-layers-expanded");
                    }, delayMs);
                }, true);
            };

            var controls = document.querySelectorAll(".leaflet-control-layers");
            controls.forEach(patch);

            var observer = new MutationObserver(function() {
                document.querySelectorAll(".leaflet-control-layers").forEach(patch);
            });
            observer.observe(document.body, { childList: true, subtree: true });
            window.setTimeout(function() {
                observer.disconnect();
            }, 5000);
        })(%d);
        """
            % delay_ms
        )
        display(Javascript(script))

    def addImage(
        self,
        image: ee.Image,
        visParams: dict | None = None,
        name: str | None = None,
        show: bool = True,
        opacity: float | None = None,
        replace: bool = True,
    ) -> dict:
        """Add an ee.Image to the Map.

        Args:
            image (ee.Image): Image to add to Map.
            visParams (dict, optional): Visualization parameters. Can have the
                following arguments: bands, min, max.
            name (str, optional): Name for the layer.
            show (bool, optional): Whether to show the layer immediately.
            opacity (float, optional): Opacity of the layer.
            replace (bool, optional): Whether to replace the layer if it already exists.

        Returns:
            dict: A dictionary containing information about the added layer, including its type, object, visualization parameters, and the ipyleaflet layer object.
        """
        # Check if layer exists
        if name is not None and name in self.EELayers.keys():
            if not replace:
                existing = self.getLayer(name)
                if existing is None:
                    raise KeyError(name)
                return existing
            else:
                # Remove Layer
                self.removeLayer(name)

        # Get URL, attribution & vis params
        params = getImageTile(image, visParams or {}, show, opacity)

        layer = ipyleaflet.TileLayer(
            url=params["url"], attribution=params["attribution"], name=name
        )

        EELayer = {
            "type": "Image",
            "object": image,
            "visParams": params["visParams"],
            "layer": layer,
        }
        return EELayer

    def addLayer(
        self,
        eeObject,
        visParams: dict | None = None,
        name: str | None = None,
        show: bool = True,
        opacity: float | None = None,
        replace=True,
    ):
        """Adds a given EE object to the map as a layer.

        :param eeObject: Earth Engine object to add to map
        :type eeObject: ee.Image || ee.Geometry || ee.Feature
        :param replace: if True, if there is a layer with the same name, this
            replace that layer.
        :type replace: bool

        For ee.Image and ee.ImageCollection see `addImage`
        for ee.Geometry and ee.Feature see `addGeometry`
        """
        if name in self.EELayers.keys():
            return None

        visParams = visParams if visParams else {}

        # CASE: ee.Image
        if isinstance(eeObject, ee.Image):
            image_name = name if name else "Image {}".format(self.addedImages)
            EELayer = self.addImage(
                eeObject,
                visParams=visParams,
                name=image_name,
                show=show,
                opacity=opacity,
                replace=replace,
            )

            self._add_EELayer(image_name, EELayer)

    def removeLayer(self, name: str) -> None:
        """Remove a layer by its name."""
        if name in self.EELayers.keys():
            self._remove_EELayer(name)
        else:
            print("Layer {} is not present in the map".format(name))
            return None

    # GETTERS
    def getLayer(self, name: str) -> dict | None:
        """Get a layer by its name.

        Args:
            name (str): the name of the layer to retrieve
        Returns:
            dict: The complete EELayer which is a dict containing the type, object, visParams, and layer.
        """
        if name in self.EELayers:
            layer = self.EELayers[name]
            return layer
        else:
            print("Layer {} is not present in the map".format(name))
            return None

    def getObject(
        self, name: str
    ) -> ee.Image | ee.Geometry | ee.Feature | ee.FeatureCollection | None:
        """Get the EE Object from a layer's name.

        Args:
            name (str): the name of the layer to retrieve the EE Object from

        Returns:
            ee.Image | ee.Geometry | ee.Feature | ee.FeatureCollection | None: The EE Object associated with the layer, or None if the layer is not found.
        """
        layer = self.getLayer(name)
        if layer:
            obj = layer["object"]
            return obj
        return None

    def getVisParams(self, name: str) -> dict | None:
        """Get the Visualization Parameters from a layer's name.

        Args:
            name (str): the name of the layer to retrieve the visualization parameters from

        Returns:
            dict | None: The visualization parameters associated with the layer, or None if the layer is not found.
        """
        layer = self.getLayer(name)
        if layer:
            vis = layer["visParams"]
            return vis
        return None

    def getLayerURL(self, name: str) -> str | None:
        """Get the layer URL by name.

        Args:
            name (str): the name of the layer to retrieve the URL from

        Returns:
            str: The URL of the layer.
        """
        layer = self.getLayer(name)
        if layer:
            tile = layer["layer"]
            return tile.url
        return None

    def getCenter(self) -> ee.Geometry:
        """Returns the coordinates at the center of the map."""
        center = self.center
        coords = inverseCoordinates(center)
        return ee.Geometry.Point(coords)

    def getBounds(self, asGeoJSON: bool = True) -> ee.Geometry | list:
        """Returns the bounds of the current map view, as a list in the format [west, south, east, north] in degrees.

        Args:
            asGeoJSON (Boolean, optional): If true, returns map bounds as GeoJSON.

        Returns:
            GeoJSONGeometry|List<Number>|String: The bounds of the map, either as a GeoJSON geometry or a list of coordinates.
        """
        bounds = inverseCoordinates(self.bounds)
        if asGeoJSON:
            return ee.Geometry.Rectangle(bounds)
        else:
            return bounds

    def centerObject(self, eeObject, zoom: int | None = None):
        """Center an eeObject.

        Args:
            eeObject: The Earth Engine object to center on the map.
            zoom (int | None, optional): The zoom level to set. If None, the zoom will be estimated to fit the bounds.
        """
        bounds = getBounds(eeObject)
        if bounds:
            try:
                inverse = inverseCoordinates(bounds)
                centroid = ee.Geometry.Polygon(inverse).centroid().getInfo()["coordinates"]
            except ee.EEException:
                centroid = [0, 0]

            self.center = inverseCoordinates(centroid)
            if zoom:
                self.zoom = zoom
            else:
                self.zoom = getZoom(bounds)
