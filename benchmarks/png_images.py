"""Run with uv run python -m benchmarks.png_images. Add --scan for ZBar and ZXing-C++."""

# ruff: noqa: T201, PLC0415
import argparse
import io
import random
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageStat

import qrcode
from qrcode.image.styles.colormasks import ImageColorMask


def cases(folder):
    logo = Path(__file__).resolve().parents[1] / "docs/assets/images/logo.png"
    mask = folder / "mask.png"
    with Image.open(logo) as source:
        ImageOps.colorize(source.convert("L"), "#153451", "#00746f").save(mask)
    noise = folder / "detail.png"
    data = random.Random(42).randbytes(256 * 256 * 3)  # noqa: S311
    Image.frombytes("RGB", (256, 256), data).point(lambda v: v // 3).save(noise)
    return {
        "plain": {},
        "logo": {"embedded_image_path": logo},
        "mask": {"color_mask": ImageColorMask(color_mask_path=mask)},
        "both": {
            "body": "rounded",
            "eye": "leaf",
            "embedded_image_path": logo,
            "color_mask": ImageColorMask(color_mask_path=mask),
        },
        "detail": {"color_mask": ImageColorMask(color_mask_path=noise)},
    }


def measure(styles, repeats, versions=(4, 16, 32)):
    print("pixels case png_ms pil_ms png_bytes pil_bytes mean_abs_RGB")
    for version in versions:
        qr = qrcode.QRCode(version=version, box_size=10, error_correction="H")
        qr.add_data("https://example.org/qr")
        qr.make()
        for name, opts in styles.items():
            times = []
            sizes = []
            images = []
            for factory in ("png", "pil"):
                samples = []
                for _ in range(repeats + 1):
                    start = time.perf_counter()
                    raw = qr.make_image(image_factory=factory, **opts).to_bytes()
                    samples.append((time.perf_counter() - start) * 1000)
                times.append(round(statistics.median(samples[1:]), 2))
                sizes.append(len(raw))
                images.append(Image.open(io.BytesIO(raw)).convert("RGB"))
            diff = ImageChops.difference(*images)
            print(
                images[0].width,
                name,
                *times,
                *sizes,
                round(statistics.mean(ImageStat.Stat(diff).mean), 3),
                flush=True,
            )


def source_sizes(folder, repeats, interlaced):
    logo = Path(__file__).resolve().parents[1] / "docs/assets/images/logo.png"
    with Image.open(logo) as src:
        rgb = src.convert("RGBA")
        rgb.putalpha(src.convert("L").point(lambda v: 255 - v))
    print("RGBA source size (410px output)")
    for size in (160, 512, 1024):
        path = folder / f"logo-{size}.png"
        rgb.resize((size, size)).save(path)
        cases = {f"rgba-{size}": {"embedded_image_path": path}}
        if interlaced:
            magick = shutil.which("magick")
            if not magick:
                raise SystemExit("Install ImageMagick to create Adam7 benchmark inputs")
            adam = folder / f"adam-{size}.png"
            subprocess.run(  # noqa: S603
                [
                    magick,
                    str(path),
                    "-depth",
                    "8",
                    "-interlace",
                    "PNG",
                    f"PNG32:{adam}",
                ],
                check=True,
            )
            if (
                adam.read_bytes()[28] != 1
                or Image.open(adam).tobytes() != Image.open(path).tobytes()
            ):
                raise ValueError("Interlaced fixture must have identical pixels")
            cases[f"adam-{size}"] = {"embedded_image_path": adam}
        measure(cases, repeats, (4,))


def scan(styles):
    import zxingcpp
    from pyzbar.pyzbar import ZBarSymbol, decode

    from benchmarks.eye_scans import captures

    for name, opts in styles.items():
        if name == "plain":
            continue
        for factory in ("png", "pil"):
            misses = {}
            count = zbar = zxing = both = 0
            for i in range(12):
                data = f"https://example.org/qr/{i:010d}"
                raw = qrcode.make(
                    data, error_correction="H", image_factory=factory, **opts
                ).to_bytes()
                for condition, img in captures(
                    Image.open(io.BytesIO(raw)).convert("L")
                ):
                    a = any(
                        hit.data == data.encode()
                        for hit in decode(img, symbols=[ZBarSymbol.QRCODE])
                    )
                    b = any(
                        hit.bytes == data.encode()
                        for hit in zxingcpp.read_barcodes(
                            img, formats=zxingcpp.BarcodeFormat.QRCode
                        )
                    )
                    if not (a and b):
                        misses[condition] = misses.get(condition, 0) + 1
                    zbar += a
                    zxing += b
                    both += a and b
                    count += 1
            print(name, factory, count, zbar, zxing, both, misses, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--interlaced",
        action="store_true",
        help="compare Adam7 sources using ImageMagick",
    )
    parser.add_argument("--sources", action="store_true")
    parser.add_argument("--scan", action="store_true")
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        styles = cases(Path(folder))
        if args.sources or args.interlaced:
            source_sizes(Path(folder), args.repeats, args.interlaced)
        elif args.scan:
            scan(styles)
        else:
            measure(styles, args.repeats)
