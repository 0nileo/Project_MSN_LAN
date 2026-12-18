import pytest
from PIL import Image

from client.avatars import load_preview
from shared.avatars import (
    AVATAR_BYTES,
    SIZE,
    SOURCE_BYTES,
    InvalidAvatar,
    check_size,
    decode_avatar,
    encode_avatar,
)


@pytest.mark.parametrize("extension", ["jpg", "jpeg", "png", "webp", "bmp"])
def test_preview_and_encode(tmp_path, extension):
    path = tmp_path / f"image.{extension}"
    Image.new("RGB", (2048, 1024), "blue").save(path)
    image = load_preview(path)
    assert image.size == (1024, 512)
    data = encode_avatar(image.crop((0, 0, 512, 512)))
    assert len(data) <= AVATAR_BYTES
    assert decode_avatar(data).size == SIZE


@pytest.mark.parametrize("extension", ["webp", "png"])
def test_animated_source(tmp_path, extension):
    path = tmp_path / f"animation.{extension}"
    Image.new("RGB", SIZE, "red").save(
        path, save_all=True, append_images=[Image.new("RGB", SIZE, "blue")]
    )
    with pytest.raises(InvalidAvatar):
        load_preview(path)
    with pytest.raises(InvalidAvatar):
        decode_avatar(path.read_bytes())


def test_limits_before_decode(tmp_path, monkeypatch):
    path = tmp_path / "image.png"
    check_size((4000, 4000), final=False)
    with pytest.raises(InvalidAvatar):
        check_size((16_000_001, 1), final=False)
    Image.new("1", (4001, 4000)).save(path)
    monkeypatch.setattr(Image.Image, "load", lambda self: pytest.fail("decoded"))
    with pytest.raises(InvalidAvatar, match="16 mega"):
        load_preview(path)
    with path.open("wb") as stream:
        stream.truncate(SOURCE_BYTES + 1)
    with pytest.raises(InvalidAvatar, match="50 MB"):
        load_preview(path)
    path.write_bytes(b"RIFF0000WEBPVP8X" + bytes(8) + b"\xff" * 6)
    with pytest.raises(InvalidAvatar, match="16 mega"):
        load_preview(path)
    path.write_bytes(b"not a picture")
    with pytest.raises(InvalidAvatar):
        load_preview(path)
