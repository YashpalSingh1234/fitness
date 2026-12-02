"""Normalize imported gallery images and keep the resized copy inside private SQLite."""
import io

from PIL import Image, ImageOps


def save_photo(repo, day, milestone, pose, content):
    try:
        if not content or len(content) > 30 * 1024 * 1024:
            raise ValueError
        with Image.open(io.BytesIO(content)) as source:
            if source.width * source.height > 30_000_000:
                raise ValueError
            photo = ImageOps.exif_transpose(source)
            photo.thumbnail((1600, 1600))
            out = io.BytesIO()
            photo.convert('RGB').save(out, format='JPEG', quality=88, optimize=True)
    except (ValueError, OSError, Image.DecompressionBombError):
        raise ValueError('Choose a supported image under 30 MB and 30 megapixels.') from None
    with repo.db:
        repo.db.execute('''INSERT INTO progress_photos(day,milestone,pose,image) VALUES(?,?,?,?)
            ON CONFLICT(milestone,pose) DO UPDATE SET day=excluded.day,image=excluded.image''',
                        (day.isoformat(), milestone, pose, out.getvalue()))
