"""Fetch the pack's data files on first use.

The statistics tables are tens of megabytes and are rebuilt on their own
schedule, so committing them would grow the repository by their full
size on every rebuild. They ship as GitHub release assets instead and
land in resources/ the first time a node needs one.

Each artifact is pinned by sha256: bump the release tag and the digest
together, never one alone, or an old cached copy will be accepted as the
new one.
"""

import os

try:
    from .utils import RESOURCES_DIR, get_logger
except ImportError:  # flat import (playground scripts put nodes/lib on sys.path)
    from utils import RESOURCES_DIR, get_logger

RELEASE = "https://github.com/alchemine/comfyui-generator-pack/releases/download/%s/%s"


logger = get_logger()


def url_for(tag, filename):
    return RELEASE % (tag, filename)


def resource(*parts):
    """Path inside the pack's single resources/ directory."""
    return os.path.join(RESOURCES_DIR, *parts)


# Everything that is not a statistics table -- the label tables, the tag
# dump, the wiki definitions, the two editable lists -- travels as one
# archive: one digest to bump, one fetch, and the repository carries no
# data at all. The statistics stay apart, so a workflow that only groups
# tags never pulls them.
BUNDLE = "resources-v5.tar.gz"
BUNDLE_TAG = "data-v7.0.0"
BUNDLE_SHA256 = "b638011a827bc2cbfd35ab14610852730fededbab028d0d8d06b5736ab4e4b06"


# Every statistics table the nodes read, built in one run from the 2026 Danbooru posts by
# playground/build_stats.py. An npz is read one array at a time, so each table loads only the
# arrays it uses.
STATS = "danbooru2026_v2.npz"
STATS_TAG = "data-v8.0.0"
STATS_SHA256 = "55f99d33d4bfc9bf02432e01eab8fc605c147486f89228b23ca01e27775787f2"


def stats(label):
    """The statistics file, downloading it on first use."""
    import numpy as np

    path = ensure(
        resource(STATS), url_for(STATS_TAG, STATS), STATS_SHA256, label, "188MB"
    )
    return np.load(path, allow_pickle=False)


def bundled(*parts):
    """Path to a file from the resource archive, unpacking it if missing.

    Any one missing member pulls the whole archive, but only the missing
    members are unpacked, which is what makes a hand-edited
    solo_conflict.txt safe: the file is already there, so a newer
    archive brought in for another file does not overwrite it.
    """
    path = resource(*parts)
    if os.path.exists(path):
        return path

    import tarfile

    archive = ensure(
        resource(BUNDLE), url_for(BUNDLE_TAG, BUNDLE), BUNDLE_SHA256, "resources", "2MB"
    )
    try:
        with tarfile.open(archive) as tar:
            missing = [
                m for m in tar.getmembers() if not os.path.exists(resource(m.name))
            ]
            tar.extractall(RESOURCES_DIR, members=missing, filter="data")
    finally:
        os.remove(archive)
    return path


def lazy(build):
    """Run `build` once, caching the result; False if it raises.

    Every table here is optional: the node degrades to passing the
    prompt through rather than failing the workflow, so callers test the
    result for truth instead of catching.
    """
    cached = []

    def get(*args):
        if not cached:
            try:
                cached.append(build(*args))
            except Exception as e:
                logger.warning("[%s] unavailable: %s", build.__name__, e)
                cached.append(False)
        return cached[0]

    get.__name__ = build.__name__
    get.__doc__ = build.__doc__
    return get


def ensure(path, url, sha256, label, note=""):
    """Return `path`, downloading and verifying it if it is missing.

    Downloads land on a .part file and are renamed only after the digest
    matches, so an interrupted fetch can never masquerade as the real
    artifact.
    """
    if os.path.exists(path):
        return path

    import hashlib
    import urllib.request

    logger.info(
        "[%s] downloading %s%s from %s"
        % (label, os.path.basename(path), note and " (%s)" % note, url)
    )
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    try:
        urllib.request.urlretrieve(url, tmp)
        digest = hashlib.sha256()
        with open(tmp, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                digest.update(chunk)
        if digest.hexdigest() != sha256:
            raise RuntimeError(
                "%s checksum mismatch (corrupt or stale download)"
                % os.path.basename(path)
            )
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    logger.info("[%s] %s ready" % (label, os.path.basename(path)))
    return path
