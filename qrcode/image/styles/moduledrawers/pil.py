from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

from qrcode.image.styles.body import BODY_SHAPES, GAP_RATIO, BodyShape
from qrcode.image.styles.moduledrawers.base import QRModuleDrawer

if TYPE_CHECKING:
    from qrcode.image.pil import PilImage
    from qrcode.main import ActiveWithNeighbors

# When drawing antialiased things, make them bigger and then shrink them down
# to size after the geometry has been drawn.
ANTIALIASING_FACTOR = 4


class StyledPilQRModuleDrawer(QRModuleDrawer):
    """
    A base class for PilImage module drawers.

    NOTE: the color that this draws in should be whatever is equivalent to
    black in the color space, and the specified QRColorMask will handle adding
    colors as necessary to the image
    """

    img: "PilImage"


class SquareModuleDrawer(StyledPilQRModuleDrawer):
    """
    Draws the modules as simple squares
    """

    def initialize(self, *args, **kwargs):
        super().initialize(*args, **kwargs)
        self.imgDraw = ImageDraw.Draw(self.img._img)

    def drawrect(self, box, is_active: bool):
        if is_active:
            self.imgDraw.rectangle(box, fill=self.img.paint_color)


class _TileDrawer(StyledPilQRModuleDrawer):
    """Rasterize each distinct neighbour pattern once per image."""

    shape: BodyShape

    def initialize(self, *args, **kwargs):
        super().initialize(*args, **kwargs)
        self.tiles = {}

    def _cached_tile(self, corners, size=None):
        """The image of a dark module with these corners rounded."""
        size = size or (self.img.box_size, self.img.box_size)
        key = corners, size
        if key not in self.tiles:
            self.tiles[key] = self._tile(corners, size)
        return self.tiles[key]

    def _tile(self, corners, size):
        scale = max(size) * ANTIALIASING_FACTOR
        mask = Image.new("L", (scale, scale))
        draw = ImageDraw.Draw(mask)
        for y, (start, end) in enumerate(self.shape.spans(scale, corners)):
            if end > start:
                draw.line((start, y, end - 1, y), fill=255)
        mask = mask.resize(size, Image.Resampling.BOX)
        tile = Image.new(self.img.mode, size, self.img.color_mask.back_color)
        tile.paste(self.img.paint_color, (0, 0, *size), mask)
        return tile

    def drawrect(self, box, is_active: "bool | ActiveWithNeighbors"):
        if not is_active:
            return
        if isinstance(is_active, bool):
            corners = self.shape.corners()
        else:
            corners = self.shape.corners(
                is_active.N, is_active.E, is_active.S, is_active.W
            )
        (x0, y0), (x1, y1) = box
        # A subclass can make its modules smaller, by overriding pixel_box().
        size = (x1 - x0 + 1, y1 - y0 + 1)
        self.img._img.paste(self._cached_tile(corners, size), box[0])


class GappedSquareModuleDrawer(_TileDrawer):
    """A centred square with a gap between adjacent modules."""

    def __init__(self, size_ratio=GAP_RATIO):
        self.size_ratio = size_ratio
        self.shape = BODY_SHAPES["gapped-square"]._replace(
            width=size_ratio, height=size_ratio
        )


class CircleModuleDrawer(_TileDrawer):
    """A full-width circle."""

    supports_eyes = False
    shape = BODY_SHAPES["circle"]


class GappedCircleModuleDrawer(_TileDrawer):
    """A centred circle with a gap between adjacent modules."""

    supports_eyes = False

    def __init__(self, size_ratio=GAP_RATIO):
        self.size_ratio = size_ratio
        self.shape = BODY_SHAPES["gapped-circle"]._replace(
            width=size_ratio, height=size_ratio
        )


class RoundedModuleDrawer(_TileDrawer):
    """Round exposed corners. A radius ratio of one gives a circle for an isolated module."""

    needs_neighbors = True

    def __init__(self, radius_ratio=1):
        self.radius_ratio = radius_ratio
        self.shape = BODY_SHAPES["rounded"]._replace(radius=radius_ratio)


class VerticalBarsDrawer(_TileDrawer):
    """Join vertical runs, rounding the top and bottom ends."""

    needs_neighbors = True

    def __init__(self, horizontal_shrink=GAP_RATIO):
        self.horizontal_shrink = horizontal_shrink
        self.shape = BODY_SHAPES["vertical-bars"]._replace(width=horizontal_shrink)


class HorizontalBarsDrawer(_TileDrawer):
    """Join horizontal runs, rounding the left and right ends."""

    needs_neighbors = True

    def __init__(self, vertical_shrink=GAP_RATIO):
        self.vertical_shrink = vertical_shrink
        self.shape = BODY_SHAPES["horizontal-bars"]._replace(height=vertical_shrink)
