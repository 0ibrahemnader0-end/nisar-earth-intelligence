import hashlib
import io
import logging
from typing import Any
import fsspec
import h5py
import numpy as np
import rasterio
from rasterio.transform import from_bounds
import shapely
from shapely.geometry import Polygon

from ..core.logging import mask_sensitive_data
from .auth import earthdata_auth
from .cache import data_cache

logger = logging.getLogger("app.data.access")


class NISARDataAccess:
    """Handles windowed reading, streaming, and subsetting of NISAR HDF5 granules."""

    def open_granule(self, granule_url: str) -> Any:
        """Open a remote or local NISAR granule as a file-like object."""
        earthdata_auth.ensure_authenticated()

        try:
            # Handle local file paths
            if not (granule_url.startswith("http://") or granule_url.startswith("https://") or granule_url.startswith("s3://")):
                return open(granule_url, "rb")

            # Try authenticated earthaccess fsspec streaming
            try:
                import earthaccess
                fs = earthaccess.get_fsspec_https_session()
                return fs.open(granule_url, mode="rb")
            except Exception:
                fs = fsspec.filesystem("https")
                return fs.open(granule_url, mode="rb")
        except PermissionError as exc:
            logger.error(f"Access denied opening {granule_url}: {mask_sensitive_data(str(exc))}")
            raise PermissionError(f"Access denied for granule: {granule_url}") from exc
        except FileNotFoundError as exc:
            logger.error(f"Granule file not found: {granule_url}")
            raise FileNotFoundError(f"Granule not found: {granule_url}") from exc
        except TimeoutError as exc:
            logger.error(f"Timeout opening granule {granule_url}")
            raise TimeoutError(f"Connection timed out opening granule: {granule_url}") from exc
        except Exception as exc:
            logger.error(f"Unexpected error opening {granule_url}: {mask_sensitive_data(str(exc))}")
            raise RuntimeError(f"Error opening granule {granule_url}: {str(exc)}") from exc

    def _compute_subset_indices(
        self,
        dataset_shape: tuple[int, int],
        dataset_bounds: tuple[float, float, float, float],
        aoi_bounds: tuple[float, float, float, float],
    ) -> tuple[slice, slice, tuple[float, float, float, float]]:
        """
        Convert AOI bounding box to array slice indices.
        dataset_bounds: (min_x, min_y, max_x, max_y)
        aoi_bounds: (min_x, min_y, max_x, max_y)
        Returns: (row_slice, col_slice, actual_subset_bounds)
        """
        rows, cols = dataset_shape
        d_minx, d_miny, d_maxx, d_maxy = dataset_bounds
        a_minx, a_miny, a_maxx, a_maxy = aoi_bounds

        # Intersect bounds
        sub_minx = max(d_minx, a_minx)
        sub_maxx = min(d_maxx, a_maxx)
        sub_miny = max(d_miny, a_miny)
        sub_maxy = min(d_maxy, a_maxy)

        if sub_minx >= sub_maxx or sub_miny >= sub_maxy:
            return slice(0, 0), slice(0, 0), (sub_minx, sub_miny, sub_maxx, sub_maxy)

        x_res = (d_maxx - d_minx) / cols
        y_res = (d_maxy - d_miny) / rows

        col_start = int(max(0, np.floor((sub_minx - d_minx) / x_res)))
        col_end = int(min(cols, np.ceil((sub_maxx - d_minx) / x_res)))

        # In standard geo grids, row 0 is top (max_y)
        row_start = int(max(0, np.floor((d_maxy - sub_maxy) / y_res)))
        row_end = int(min(rows, np.ceil((d_maxy - sub_miny) / y_res)))

        actual_bounds = (
            d_minx + col_start * x_res,
            d_maxy - row_end * y_res,
            d_minx + col_end * x_res,
            d_maxy - row_start * y_res,
        )

        return slice(row_start, max(row_start + 1, row_end)), slice(col_start, max(col_start + 1, col_end)), actual_bounds

    def read_gcov_subset(
        self,
        granule_url: str,
        aoi_polygon: shapely.Polygon,
        polarization: str = "HHHH",
    ) -> tuple[np.ndarray, dict[str, Any]]:
        """
        Read GCOV covariance backscatter subset for specified AOI and polarization.
        Path: /science/LSAR/GCOV/grids/frequencyA/{polarization}
        """
        aoi_wkt = aoi_polygon.wkt
        cache_key = data_cache.make_key(granule_url, aoi_wkt, f"GCOV_{polarization}")

        cached = data_cache.get(cache_key)
        if cached is not None:
            data, metadata = cached
            return data, metadata

        aoi_bounds = aoi_polygon.bounds  # (minx, miny, maxx, maxy)

        try:
            file_obj = self.open_granule(granule_url)
            with h5py.File(file_obj, "r") as h5:
                # Target dataset path
                path = f"/science/LSAR/GCOV/grids/frequencyA/{polarization}"
                if path not in h5:
                    available = list(h5.get("/science/LSAR/GCOV/grids/frequencyA", {}).keys())
                    raise KeyError(
                        f"Polarization dataset '{polarization}' not found at {path}. Available: {available}"
                    )

                ds = h5[path]
                shape = ds.shape

                # Read projection/coordinates
                grid_group = h5["/science/LSAR/GCOV/grids/frequencyA"]
                if "xCoordinates" in grid_group and "yCoordinates" in grid_group:
                    x_coords = grid_group["xCoordinates"][:]
                    y_coords = grid_group["yCoordinates"][:]
                    d_minx, d_maxx = float(np.min(x_coords)), float(np.max(x_coords))
                    d_miny, d_maxy = float(np.min(y_coords)), float(np.max(y_coords))
                else:
                    # Fallback to AOI bounds or granule attributes
                    d_minx, d_miny, d_maxx, d_maxy = aoi_bounds

                row_slice, col_slice, sub_bounds = self._compute_subset_indices(
                    shape, (d_minx, d_miny, d_maxx, d_maxy), aoi_bounds
                )

                # Windowed read
                subset_data = ds[row_slice, col_slice].astype(np.float32)

                # Handle nodata
                nodata = float(ds.attrs.get("_FillValue", np.nan))
                if not np.isnan(nodata):
                    subset_data[subset_data == nodata] = np.nan

                h, w = subset_data.shape
                transform = from_bounds(
                    sub_bounds[0], sub_bounds[1], sub_bounds[2], sub_bounds[3], w, h
                )

                metadata: dict[str, Any] = {
                    "crs": "EPSG:4326",
                    "transform": list(transform),
                    "bounds": list(sub_bounds),
                    "shape": list(subset_data.shape),
                    "nodata": -9999.0,
                    "polarization": polarization,
                }

                data_cache.put(cache_key, subset_data, metadata)
                return subset_data, metadata

        except (KeyError, ValueError, OSError) as exc:
            logger.error(f"Corrupt or invalid HDF5 file for {granule_url}: {str(exc)}")
            raise RuntimeError(f"Corrupt or invalid NISAR HDF5 dataset: {str(exc)}") from exc
        except Exception as exc:
            logger.error(f"Failed to read GCOV subset: {mask_sensitive_data(str(exc))}")
            raise

    def read_gunw_subset(
        self,
        granule_url: str,
        aoi_polygon: shapely.Polygon,
    ) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
        """
        Read GUNW unwrappedPhase and coherenceMagnitude for specified AOI.
        Path: /science/LSAR/GUNW/grids/frequencyA/
        """
        aoi_wkt = aoi_polygon.wkt
        cache_key = data_cache.make_key(granule_url, aoi_wkt, "GUNW")

        cached = data_cache.get(cache_key)
        if cached is not None:
            phase_data, metadata = cached
            coherence_data = metadata.get("_coherence_array")
            if coherence_data is not None:
                return phase_data, coherence_data, metadata

        aoi_bounds = aoi_polygon.bounds

        try:
            file_obj = self.open_granule(granule_url)
            with h5py.File(file_obj, "r") as h5:
                phase_path = "/science/LSAR/GUNW/grids/frequencyA/unwrappedPhase"
                coherence_path = "/science/LSAR/GUNW/grids/frequencyA/coherenceMagnitude"

                if phase_path not in h5:
                    raise KeyError(f"unwrappedPhase dataset not found in {granule_url}")

                phase_ds = h5[phase_path]
                shape = phase_ds.shape

                grid_group = h5["/science/LSAR/GUNW/grids/frequencyA"]
                if "xCoordinates" in grid_group and "yCoordinates" in grid_group:
                    x_coords = grid_group["xCoordinates"][:]
                    y_coords = grid_group["yCoordinates"][:]
                    d_minx, d_maxx = float(np.min(x_coords)), float(np.max(x_coords))
                    d_miny, d_maxy = float(np.min(y_coords)), float(np.max(y_coords))
                else:
                    d_minx, d_miny, d_maxx, d_maxy = aoi_bounds

                row_slice, col_slice, sub_bounds = self._compute_subset_indices(
                    shape, (d_minx, d_miny, d_maxx, d_maxy), aoi_bounds
                )

                phase_data = phase_ds[row_slice, col_slice].astype(np.float32)

                if coherence_path in h5:
                    coherence_data = h5[coherence_path][row_slice, col_slice].astype(np.float32)
                else:
                    coherence_data = np.ones_like(phase_data, dtype=np.float32) * 0.8

                h, w = phase_data.shape
                transform = from_bounds(
                    sub_bounds[0], sub_bounds[1], sub_bounds[2], sub_bounds[3], w, h
                )

                metadata: dict[str, Any] = {
                    "crs": "EPSG:4326",
                    "transform": list(transform),
                    "bounds": list(sub_bounds),
                    "shape": list(phase_data.shape),
                    "nodata": -9999.0,
                    "_coherence_array": coherence_data,
                }

                data_cache.put(cache_key, phase_data, metadata)
                return phase_data, coherence_data, metadata

        except (KeyError, ValueError, OSError) as exc:
            logger.error(f"Corrupt or invalid GUNW HDF5 dataset for {granule_url}: {str(exc)}")
            raise RuntimeError(f"Corrupt or invalid NISAR GUNW dataset: {str(exc)}") from exc
        except Exception as exc:
            logger.error(f"Failed to read GUNW subset: {mask_sensitive_data(str(exc))}")
            raise


# Singleton instance
nisar_data_access = NISARDataAccess()
