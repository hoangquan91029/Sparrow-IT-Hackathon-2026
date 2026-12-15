"""Link to the GEOS C ABI already loaded by the installed Shapely build."""

import ctypes.util
import subprocess
from pathlib import Path

import shapely

root = Path(__file__).resolve().parent
out = root / "sparrow/target/release"
out.mkdir(parents=True, exist_ok=True)
lib = next(
    (Path(shapely.__file__).resolve().parent.parent / "shapely.libs").glob(
        "libgeos_c*.so*"
    ),
    None,
)
if lib:
    link = str(lib)
else:
    system = ctypes.util.find_library("geos_c")
    if not system:
        raise SystemExit(
            "GEOS C library missing. Install Shapely from requirements.txt."
        )
    link = system if Path(system).is_absolute() else "-l:" + system
subprocess.run(
    [
        "rustc",
        "--edition=2021",
        "-O",
        "--crate-type",
        "cdylib",
        str(root / "native/lib.rs"),
        "-C",
        "link-arg=" + link,
        "-o",
        str(out / "libnesting.so"),
    ],
    check=True,
)
