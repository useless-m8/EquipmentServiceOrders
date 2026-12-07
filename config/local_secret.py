from pathlib import Path
import secrets


def development_secret(base_dir: Path):
    path = base_dir / ".tmp" / "django-secret.key"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(secrets.token_urlsafe(64))
    except FileExistsError:
        pass
    return path.read_text(encoding="utf-8").strip()
