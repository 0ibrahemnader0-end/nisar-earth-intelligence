import hashlib
import json
import logging
import os
from pathlib import Path
import time
from typing import Any
import numpy as np

from ..core.config import get_settings

logger = logging.getLogger("app.data.cache")


class DataCache:
    """Manages disk-based NPZ and image overlay caching."""

    def __init__(self, cache_dir: str | Path | None = None) -> None:
        if cache_dir is None:
            cache_dir = get_settings().DATA_CACHE_DIR
        self.cache_dir = Path(cache_dir).resolve()
        self.overlay_dir = self.cache_dir / "overlays"
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        """Ensure caching directories exist."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.overlay_dir.mkdir(parents=True, exist_ok=True)

    def make_key(self, granule_id: str, aoi_wkt: str, extra: str = "") -> str:
        """Generate SHA256 cache key from granule ID, AOI WKT, and extra parameters."""
        raw = f"{granule_id}:{aoi_wkt}:{extra}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> tuple[np.ndarray, dict[str, Any]] | None:
        """Load array and metadata from cached NPZ file if present."""
        npz_path = self.cache_dir / f"{key}.npz"
        if not npz_path.exists():
            return None

        try:
            with np.load(npz_path, allow_pickle=True) as loaded:
                data = loaded["data"]
                meta_json = str(loaded["metadata"])
                metadata: dict[str, Any] = json.loads(meta_json) if meta_json else {}

                # If extra arrays were stored in metadata (like coherence)
                if "_has_coherence" in metadata and "coherence" in loaded:
                    metadata["_coherence_array"] = loaded["coherence"]

                return data, metadata
        except Exception as exc:
            logger.warning(f"Error reading cache file {npz_path}: {exc}")
            return None

    def put(self, key: str, data: np.ndarray, metadata: dict[str, Any]) -> Path:
        """Save data array and metadata to compressed NPZ."""
        self._ensure_dirs()
        npz_path = self.cache_dir / f"{key}.npz"

        # Separate special ndarray fields from metadata before JSON encoding
        meta_to_save = dict(metadata)
        extra_arrays = {}

        if "_coherence_array" in meta_to_save:
            extra_arrays["coherence"] = meta_to_save.pop("_coherence_array")
            meta_to_save["_has_coherence"] = True

        meta_json = json.dumps(meta_to_save, default=str)

        try:
            np.savez_compressed(
                npz_path,
                data=data,
                metadata=np.array(meta_json),
                **extra_arrays,
            )
            return npz_path
        except Exception as exc:
            logger.error(f"Failed to write cache file {npz_path}: {exc}")
            raise

    def clear_old(self, max_age_hours: int = 72) -> int:
        """Delete cache entries older than specified age in hours. Returns count deleted."""
        cutoff = time.time() - (max_age_hours * 3600)
        deleted_count = 0

        for p in self.cache_dir.glob("**/*"):
            if p.is_file():
                try:
                    if p.stat().st_mtime < cutoff:
                        p.unlink()
                        deleted_count += 1
                except Exception as exc:
                    logger.warning(f"Failed to remove expired cache file {p}: {exc}")

        logger.info(f"Cleaned up {deleted_count} cached files older than {max_age_hours} hours")
        return deleted_count

    def get_overlay(self, job_id: str) -> Path | None:
        """Retrieve path to cached PNG overlay image."""
        overlay_path = self.overlay_dir / f"{job_id}.png"
        if overlay_path.exists():
            return overlay_path
        return None

    def put_overlay(self, job_id: str, image_data: bytes, bounds: list[float]) -> Path:
        """Save overlay PNG image and bounds metadata."""
        self._ensure_dirs()
        overlay_path = self.overlay_dir / f"{job_id}.png"
        meta_path = self.overlay_dir / f"{job_id}.json"

        overlay_path.write_bytes(image_data)
        meta_path.write_text(json.dumps({"bounds": bounds, "job_id": job_id}))

        return overlay_path


# Singleton cache instance
data_cache = DataCache()
