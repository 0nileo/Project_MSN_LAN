from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

SOURCE_BYTES = 50_000_000
MAX_PIXELS = 16_000_000
AVATAR_BYTES = 500_000
SIZE = (512, 512)


class InvalidAvatar(ValueError):
    pass


def check_size(size: tuple[int, int], *, final: bool):
    width, height = size
    if min(size) < 1 or width * height > MAX_PIXELS:
        raise InvalidAvatar("La imagen supera los 16 megapíxeles o es inválida.")
    if final and size != SIZE:
        raise InvalidAvatar("El avatar debe medir 512 × 512.")


def webp_size(header: bytes) -> tuple[int, int]:
    # The WebP decoder may allocate its canvas during Image.open().
    kind = header[12:16]
    if len(header) >= 30 and kind == b"VP8X":
        if header[20] & 2:
            raise InvalidAvatar("No se admiten animaciones.")
        return (
            1 + int.from_bytes(header[24:27], "little"),
            1 + int.from_bytes(header[27:30], "little"),
        )
    if len(header) >= 25 and kind == b"VP8L" and header[20] == 0x2F:
        bits = int.from_bytes(header[21:25], "little")
        return (bits & 16383) + 1, ((bits >> 14) & 16383) + 1
    if len(header) >= 30 and kind == b"VP8 " and header[23:26] == b"\x9d\x01\x2a":
        return (
            int.from_bytes(header[26:28], "little") & 16383,
            int.from_bytes(header[28:30], "little") & 16383,
        )
    raise InvalidAvatar("Cabecera WebP inválida.")


def _decode(stream, *, final: bool) -> Image.Image:
    header = stream.read(30)
    stream.seek(0)
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        check_size(webp_size(header), final=final)
    elif final:
        raise InvalidAvatar("Se requiere WebP.")
    formats = ("WEBP",) if final else ("JPEG", "PNG", "WEBP", "BMP")
    try:
        with Image.open(stream, formats=formats) as source:
            check_size(source.size, final=final)
            if (
                getattr(source, "is_animated", False)
                or getattr(source, "n_frames", 1) != 1
            ):
                raise InvalidAvatar("No se admiten animaciones.")
            if not final:
                # Avoid a full-size premultiplied alpha copy for large previews.
                if source.mode in ("RGBA", "LA") and max(source.size) > 2048:
                    source.thumbnail((2048, 2048), Image.Resampling.NEAREST)
                source.thumbnail((1024, 1024), Image.Resampling.BILINEAR)
                ImageOps.exif_transpose(source, in_place=True)
            rgba = source.convert("RGBA")
            rgba.info.clear()
            return rgba
    except InvalidAvatar:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise InvalidAvatar("Imagen inválida o dañada.") from exc


def preview(path: Path) -> Image.Image:
    with path.open("rb") as stream:
        if stream.seek(0, 2) > SOURCE_BYTES:
            raise InvalidAvatar("El archivo supera los 50 MB.")
        stream.seek(0)
        return _decode(stream, final=False)


def decode_avatar(data: bytes) -> Image.Image:
    if not data or len(data) > AVATAR_BYTES:
        raise InvalidAvatar("Avatar vacío o superior a 500 KB.")
    return _decode(BytesIO(data), final=True)


def encode_avatar(image: Image.Image) -> bytes:
    check_size(image.size, final=True)
    for quality in (90, 75, 55, 35):
        output = BytesIO()
        image.save(output, "WEBP", quality=quality)
        if output.tell() <= AVATAR_BYTES:
            return output.getvalue()
    raise InvalidAvatar("No se pudo reducir el avatar a 500 KB.")
