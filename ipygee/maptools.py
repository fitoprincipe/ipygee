"""Map tools for ipygee, including functions to get image tiles from Earth Engine."""

import math
from typing import Any

import ee


def visparamsStrToList(params: str) -> list:
    """Transform a string formatted as needed by ee.data.getMapId to a list.

    Args:
        params (str): String formatted as needed by ee.data.getMapId.

    Returns:
        list: List of individual parameters.
    """
    proxy_bands = []
    bands = params.split(",")
    for band in bands:
        proxy_bands.append(band.strip())
    return proxy_bands


def visparamsListToStr(params: list) -> str:
    """Transform a list to a string formatted as needed by ee.data.getMapId.

    Args:
        params (list): List of parameters to convert.

    Returns:
        str: String formatted as needed by ee.data.getMapId.

    :param params: params to convert
    :type params: list
    :return: a string formatted as needed by ee.data.getMapId
    :rtype: str
    """
    n = len(params)
    if n == 1:
        newbands = "{}".format(params[0])
    elif n == 3:
        newbands = "{},{},{}".format(params[0], params[1], params[2])
    else:
        newbands = "{}".format(params[0])
    return newbands


def getImageTile(
    image: ee.Image,
    visParams: dict,
    show: bool = True,
    opacity: float | None = None,
    overlay: bool = True,
) -> dict:
    """Get an image tile from Earth Engine with the specified visualization parameters.

    Args:
        image (ee.Image): The Earth Engine image.
        visParams (dict): Visualization parameters.
        show (bool, optional): Whether to show the image. Defaults to True.
        opacity (float | None, optional): Opacity of the image. Defaults to None.
        overlay (bool, optional): Whether to overlay the image. Defaults to True.

    Returns:
        dict: Dictionary containing the tile URL, attribution, overlay status, show status, opacity, and visualization parameters.
    """
    proxy: dict[str, Any] = {}
    params: dict[str, Any] = visParams if visParams else {}

    # BANDS #############
    def default_bands(image: ee.Image) -> list[str]:
        bandnames: list[str] = image.bandNames().getInfo()
        if len(bandnames) < 3:
            bands = [bandnames[0]]
        else:
            bands = [bandnames[0], bandnames[1], bandnames[2]]
        return bands

    raw_bands: Any = params.get("bands")
    # not using .get default value to avoid calling default_bands unnecessarily
    if raw_bands is None:
        raw_bands = default_bands(image)

    bands: str | list[str]
    if isinstance(raw_bands, (str, list)):
        bands = raw_bands
    else:
        bands = default_bands(image)

    # if the passed bands is a string formatted like required by GEE, get the
    # list out of it
    bands_list: list[str]
    if isinstance(bands, str):
        bands_list = visparamsStrToList(bands)
    else:
        bands_list = bands
    bands_str = visparamsListToStr(bands_list)

    # Set proxy parameters
    proxy["bands"] = bands_str

    # MIN #################
    themin: str = params.get("min", "0")

    # if the passed min is a list, convert to the format required by GEE
    if isinstance(themin, list):
        themin = visparamsListToStr(themin)

    proxy["min"] = themin

    # MAX #################
    def default_max(image, bands):
        proxy_maxs = []
        maxs = {
            "float": 1,
            "double": 1,
            "int8": ((2**8) - 1) / 2,
            "uint8": (2**8) - 1,
            "int16": ((2**16) - 1) / 2,
            "uint16": (2**16) - 1,
            "int32": ((2**32) - 1) / 2,
            "uint32": (2**32) - 1,
            "int64": ((2**64) - 1) / 2,
        }
        types = image.select(bands).getInfo()["bands"]
        for band_info in types:
            ty = band_info["data_type"]
            themax = ty.get("max")
            if themax is None:
                themax = maxs.get(ty, 1)
            proxy_maxs.append(themax)
        return proxy_maxs

    themax: Any | None = params.get("max")
    if themax is None:
        themax = default_max(image, bands_list)

    # if the passed max is a list or the max is computed by the default function
    # convert to the format required by GEE
    if isinstance(themax, list):
        themax = visparamsListToStr(themax)

    proxy["max"] = themax

    # PALETTE ################
    if "palette" in params:
        if len(bands_list) == 1:
            raw_palette: Any = params.get("palette")
            palette: list[str] | None
            if isinstance(raw_palette, str):
                palette = visparamsStrToList(raw_palette)
            elif isinstance(raw_palette, list):
                palette = raw_palette
            else:
                palette = None
            if palette is not None:
                toformat = "{}," * len(palette)
                proxy["palette"] = toformat[:-1].format(*palette)
        else:
            print("Can't use palette parameter with more than one band")

    # Get the MapID and Token after applying parameters
    image_info = image.getMapId(proxy)
    fetcher = image_info["tile_fetcher"]
    tiles = fetcher.url_format
    attribution = (
        'Map Data &copy; <a href="https://earthengine.google.com/">Google Earth Engine</a> '
    )
    overlay = overlay

    return {
        "url": tiles,
        "attribution": attribution,
        "overlay": overlay,
        "show": show,
        "opacity": opacity,
        "visParams": proxy,
    }


def unpack(iterable):
    """Helper function to unpack an iterable."""
    unpacked = []
    for tt in iterable:
        for t in tt:
            unpacked.append(t)
    return unpacked


def getRegion(eeobject, bounds: bool = False, error: int = 1) -> list:
    """Gets the region of a given geometry to use in exporting tasks. The argument can be a Geometry, Feature or Image.

    Args:
        eeobject: The Earth Engine object (Geometry, Feature, Image, FeatureCollection, or ImageCollection) to get the region of.
        bounds: Boolean indicating whether to get the bounding region. Defaults to False.
        error: Error parameter for ee.Element.geometry. Defaults to 1.

    Returns:
        The region coordinates ready to use in a client-side EE function.
    """

    def dispatch(geometry):
        info = geometry.getInfo()
        geomtype = info["type"]
        if geomtype == "GeometryCollection":
            geometries = info["geometries"]
            region = []
            for geom in geometries:
                this_type = geom["type"]
                if this_type in ["Polygon", "Rectangle"]:
                    region.append(geom["coordinates"][0])
                elif this_type in ["MultiPolygon"]:
                    geometries2 = geom["coordinates"]
                    region.append(unpack(geometries2))

        elif geomtype == "MultiPolygon":
            subregion = info["coordinates"]
            region = unpack(subregion)
        else:
            region = info["coordinates"]

        return region

    # Geometry
    if isinstance(eeobject, ee.Geometry):
        geometry = eeobject.bounds() if bounds else eeobject
        region = dispatch(geometry)
    # Feature and Image
    elif isinstance(eeobject, (ee.Feature, ee.Image)):
        geometry = eeobject.geometry(error).bounds() if bounds else eeobject.geometry(error)
        region = dispatch(geometry)
    # FeatureCollection and ImageCollection
    elif isinstance(eeobject, (ee.FeatureCollection, ee.ImageCollection)):
        if bounds:
            geometry = eeobject.geometry(error).bounds()
        else:
            geometry = eeobject.geometry(error).dissolve()
        region = dispatch(geometry)
    # List
    elif isinstance(eeobject, list):
        condition = all([isinstance(item, list) for item in eeobject])
        if condition:
            region = eeobject
    else:
        region = eeobject

    return region


def isPoint(item: list | tuple) -> bool:
    """Determine if the given list has the structure of a point. This is: it is a list or tuple with two int or float items."""
    if isinstance(item, list) or isinstance(item, tuple):
        if len(item) == 2:
            lon = item[0]
            if isinstance(lon, int) or isinstance(lon, float):
                return True
            else:
                return False
        else:
            return False
    else:
        return False


def inverseCoordinates(
    coords: list[Any] | tuple[Any, ...],
) -> list[Any] | tuple[Any, ...]:
    """Inverse a set of coordinates (any nesting depth).

    Args:
        coords (list[Any] | tuple[Any, ...]): A nested list or tuple of coordinates.

    Returns:
        list[Any] | tuple[Any, ...]: The coordinates with latitude and longitude inverted.
    """
    newlist = []
    if isPoint(coords):
        return [coords[1], coords[0]]
    elif not isinstance(coords, list) and not isinstance(coords, tuple):
        raise ValueError("coordinates to inverse must be minimum a point")
    for it in coords:
        p = isPoint(it)
        if not p and (isinstance(it, list) or isinstance(it, tuple)):
            newlist.append(inverseCoordinates(it))
        else:
            newp = [it[1], it[0]]
            newlist.append(newp)
    return newlist


def getBounds(eeObject):
    """Get the bounds of an Earth Engine object or a list of coordinates.

    Args:
        eeObject: The Earth Engine object or list of coordinates to get the bounds for.

    Returns:
        list: The bounds of the object in the format [[south, west], [north, east]] or None if unbounded.
    """
    if isinstance(eeObject, list):
        bounds = eeObject
    else:
        # Make a buffer if object is a Point
        if isinstance(eeObject, ee.Geometry):
            t = eeObject.type().getInfo()
            if t == "Point":
                eeObject = eeObject.buffer(1000)

        bounds = getRegion(eeObject, True)

    # Catch unbounded images
    unbounded = [[[-180.0, -90.0], [180.0, -90.0], [180.0, 90.0], [-180.0, 90.0], [-180.0, -90.0]]]

    if bounds == unbounded:
        print("can't center object because it is unbounded")
        return None

    bounds = inverseCoordinates(bounds)
    return bounds


def getZoom(bounds: list) -> int:
    """Estimate the zoom level to fit the given bounds.

    https://stackoverflow.com/questions/6048975/google-maps-v3-how-to-calculate-the-zoom-level-for-a-given-bounds

    Args:
        bounds (list): List of coordinates in the format [[south, west], [north, east]]

    Returns:
        int: Zoom level
    """
    bounds = bounds[0]
    sw = bounds[0]
    ne = bounds[2]

    sw_lon = sw[1]
    sw_lat = sw[0]
    ne_lon = ne[1]
    ne_lat = ne[0]

    WORLD_DIM = {"height": 256, "width": 256}
    ZOOM_MAX = 21

    def latRad(lat):
        sin = math.sin(lat * math.pi / 180)
        radX2 = math.log((1 + sin) / (1 - sin)) / 2
        return max(min(radX2, math.pi), -math.pi) / 2

    def zoom(mapPx, worldPx, fraction):
        return math.floor(math.log(mapPx / worldPx / fraction) / math.log(2))

    latFraction = float(latRad(ne_lat) - latRad(sw_lat)) / math.pi

    lngDiff = ne_lon - sw_lon

    lngFraction = (lngDiff + 360) if (lngDiff < 0) else lngDiff
    lngFraction = lngFraction / 360

    latZoom = zoom(400, WORLD_DIM["height"], latFraction)
    lngZoom = zoom(970, WORLD_DIM["width"], lngFraction)

    return int(min(latZoom, lngZoom, ZOOM_MAX))
