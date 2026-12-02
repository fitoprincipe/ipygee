"""Pytest session configuration."""

import ee
import pytest_gee
from pytest import fixture


def pytest_configure() -> None:
    """Initialize earth engine according to the environment."""
    pytest_gee.init_ee_from_service_account()


@fixture
def point_in_patagonia():
    """Return a point in Patagonia."""
    return ee.Geometry.Point([-72, -42])


@fixture
def polygon_in_patagonia(point_in_patagonia):
    """Create a polygon around a point in Patagonia by buffering it by 10 km."""
    return point_in_patagonia.buffer(10000)  # Buffer by 10 km to create a polygon around the point


@fixture
def image_in_patagonia(polygon_in_patagonia):
    """Get the first Sentinel-2 Harmonized image in Patagonia within the specified date range."""
    collection = (
        ee.ImageCollection("COPERNICUS/S2_HARMONIZED")
        .filterBounds(polygon_in_patagonia)
        .filterDate("2019-01-01", "2019-02-01")
    )
    image = collection.first()
    return image
