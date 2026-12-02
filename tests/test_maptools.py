"""Test the maptools module."""

from ipygee import maptools


def test_get_image_tile_complete_visparams(image_in_patagonia, data_regression):
    """Test getImageTile with complete visualization parameters."""
    vis_params = {"min": 0, "max": 3000, "bands": ["B4", "B3", "B2"]}
    tile = maptools.getImageTile(image_in_patagonia, vis_params)
    url = tile.pop("url")
    data_regression.check(tile)
    # check that URL is the expected format
    assert (
        url.startswith("https://earthengine.googleapis.com/v1/projects/")
        and "/tiles/{z}/{x}/{y}" in url
    )


def test_get_image_tile_no_visparams(image_in_patagonia, data_regression):
    """Test getImageTile with no visualization parameters."""
    tile = maptools.getImageTile(image_in_patagonia, visParams=None)
    url = tile.pop("url")
    data_regression.check(tile)
    # check that URL is the expected format
    assert (
        url.startswith("https://earthengine.googleapis.com/v1/projects/")
        and "/tiles/{z}/{x}/{y}" in url
    )
