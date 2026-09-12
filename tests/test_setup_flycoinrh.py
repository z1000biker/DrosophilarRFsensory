from pathlib import Path
import importlib.util


def load_setup_module():
    path = Path(__file__).parents[1] / "scripts" / "setup_flycoinrh.py"
    spec = importlib.util.spec_from_file_location("setup_flycoinrh", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_dataset_urls_use_official_flat_connectome_directory():
    setup = load_setup_module()
    assert setup.BASE.endswith("/connectome-data/flat-connectome")
    assert set(setup.FILES) == {
        "body-annotations-male-cns-v1.0-minconf-0.5.feather",
        "body-neurotransmitters-male-cns-v1.0.feather",
        "connectome-weights-male-cns-v1.0-minconf-0.5.feather",
    }
