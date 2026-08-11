from gpu_guard import __version__


def test_package_version_is_target_release() -> None:
    assert __version__ == "0.1.0"
