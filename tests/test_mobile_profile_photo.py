import base64
import io

from PIL import Image
import pytest

from services.mobile_profile import profile_photo_thumbnail


def test_thumbnail_is_bounded_and_strips_metadata(tmp_path):
    folder = tmp_path / "profiles"
    folder.mkdir()
    original = Image.new("RGB", (700, 500), "red")
    exif = Image.Exif()
    exif[270] = "private metadata"
    original.save(folder / "account.jpg", exif=exif)
    result = profile_photo_thumbnail("/static/uploads/profiles/account.jpg", [str(tmp_path)])
    assert result["available"] is True
    assert result["mime_type"] == "image/jpeg"
    thumbnail = base64.b64decode(result["image_base64"], validate=True)
    assert len(thumbnail) <= 128 * 1024
    with Image.open(io.BytesIO(thumbnail)) as image:
        assert max(image.size) == 256
        assert not image.getexif()


@pytest.mark.parametrize("path", ["uploads/../outside.jpg", "https://example.test/photo.jpg",
                                  "C:/photo.jpg", "uploads/C:/photo.jpg", "uploads/missing.jpg"])
def test_invalid_paths_never_expose_files(tmp_path, path):
    with pytest.raises(ValueError):
        profile_photo_thumbnail(path, [str(tmp_path)])


def test_missing_photo_is_an_explicit_empty_state(tmp_path):
    assert profile_photo_thumbnail(None, [str(tmp_path)]) == {
        "available": False, "mime_type": None, "image_base64": None,
    }


def test_legacy_upload_fallback_and_invalid_content(tmp_path):
    current = tmp_path / "current"
    legacy = tmp_path / "legacy"
    (legacy / "selfies").mkdir(parents=True)
    photo = legacy / "selfies" / "photo.png"
    Image.new("RGB", (32, 32), "blue").save(photo)
    roots = [str(current), str(legacy)]
    assert profile_photo_thumbnail("uploads/selfies/photo.png", roots)["available"]
    photo.write_text("not an image")
    with pytest.raises(ValueError):
        profile_photo_thumbnail("uploads/selfies/photo.png", roots)


def test_file_and_pixel_limits(tmp_path):
    large = tmp_path / "large.jpg"
    with large.open("wb") as stream:
        stream.seek(10 * 1024 * 1024)
        stream.write(b"x")
    with pytest.raises(ValueError):
        profile_photo_thumbnail("uploads/large.jpg", [str(tmp_path)])
    Image.new("1", (5000, 4100)).save(tmp_path / "pixels.png")
    with pytest.raises(ValueError):
        profile_photo_thumbnail("uploads/pixels.png", [str(tmp_path)])


def test_resolved_symlink_cannot_escape_upload_root(tmp_path):
    root = tmp_path / "uploads"
    root.mkdir()
    outside = tmp_path / "outside.jpg"
    Image.new("RGB", (10, 10), "red").save(outside)
    try:
        (root / "photo.jpg").symlink_to(outside)
    except OSError:
        pytest.skip("Host does not allow creating test symlinks")
    with pytest.raises(ValueError):
        profile_photo_thumbnail("uploads/photo.jpg", [str(root)])
