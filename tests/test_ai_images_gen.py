import hashlib
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / ".claude"
    / "skills"
    / "ai-images"
    / "scripts"
    / "gen.py"
)
_SPEC = importlib.util.spec_from_file_location("ai_images_gen", SCRIPT)
gen = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gen)

KLEIN = "black-forest-labs/FLUX.2-klein-4B"


class FakeGenerator:
    def __init__(self, device):
        self.device = device
        self.seed = None

    def manual_seed(self, seed):
        self.seed = seed
        return self


def fake_torch(cuda=True, mps=False):
    return types.SimpleNamespace(
        __version__="2.14.1",
        bfloat16="bf16",
        Generator=FakeGenerator,
        cuda=types.SimpleNamespace(is_available=lambda: cuda),
        backends=types.SimpleNamespace(mps=types.SimpleNamespace(is_available=lambda: mps)),
    )


class FakeImage:
    saved_info = None

    def save(self, path, pnginfo=None):
        FakeImage.saved_info = pnginfo
        Path(path).write_bytes(b"png")


class FakePngInfo:
    def __init__(self):
        self.text = {}

    def add_text(self, key, value):
        self.text[key] = value


class FakeRef:
    def __init__(self, path):
        self.path = path
        self.mode = None

    def convert(self, mode):
        self.mode = mode
        return self


def fake_pil():
    image = types.SimpleNamespace(open=FakeRef)
    png = types.SimpleNamespace(PngInfo=FakePngInfo)
    return types.SimpleNamespace(Image=image, PngImagePlugin=png)


class FakePipe:
    loaded = {}
    called = {}

    @classmethod
    def from_pretrained(cls, model, **kwargs):
        cls.loaded = {"model": model, **kwargs}
        return cls()

    def to(self, device):
        FakePipe.loaded["device"] = device
        return self

    def __call__(self, **kwargs):
        FakePipe.called = kwargs
        return types.SimpleNamespace(images=[FakeImage()])


@pytest.fixture(name="stand_ins")
def _stand_ins(monkeypatch):
    FakePipe.loaded, FakePipe.called = {}, {}
    FakeImage.saved_info = None
    pil = fake_pil()
    monkeypatch.setitem(sys.modules, "torch", fake_torch())
    monkeypatch.setitem(
        sys.modules,
        "diffusers",
        types.SimpleNamespace(DiffusionPipeline=FakePipe, __version__="0.39.0"),
    )
    monkeypatch.setitem(sys.modules, "PIL", pil)
    monkeypatch.setitem(sys.modules, "PIL.Image", pil.Image)
    monkeypatch.setitem(sys.modules, "PIL.PngImagePlugin", pil.PngImagePlugin)


class TestParseArgs:
    def test_defaults(self, monkeypatch):
        monkeypatch.delenv("AI_IMAGES_MODEL", raising=False)
        args = gen.parse_args(["a lighthouse"])
        assert (args.prompt, args.model, args.out) == ("a lighthouse", KLEIN, Path("ai-image.png"))
        assert (args.seed, args.steps, args.width, args.height) == (None, None, 1024, 1024)
        assert args.ref == []

    def test_ref_repeats(self):
        assert gen.parse_args(["x", "--ref", "a.png", "--ref", "b.png"]).ref == [
            Path("a.png"),
            Path("b.png"),
        ]

    def test_the_environment_picks_the_model(self, monkeypatch):
        monkeypatch.setenv("AI_IMAGES_MODEL", "some/model")
        assert gen.parse_args(["x"]).model == "some/model"

    def test_the_flag_beats_the_environment(self, monkeypatch):
        monkeypatch.setenv("AI_IMAGES_MODEL", "some/model")
        assert gen.parse_args(["x", "--model", "other/model"]).model == "other/model"


class TestSamplerSettings:
    def test_a_distilled_klein_runs_four_steps_without_guidance(self):
        assert gen.sampler_settings(KLEIN) == {"num_inference_steps": 4, "guidance_scale": 1.0}

    def test_a_base_klein_is_not_distilled(self):
        assert gen.sampler_settings("black-forest-labs/FLUX.2-klein-base-4B") == {}

    def test_any_other_model_keeps_the_pipelines_defaults(self):
        assert gen.sampler_settings("black-forest-labs/FLUX.2-dev") == {}


class TestPickDevice:
    def test_cuda_first(self):
        assert gen.pick_device(fake_torch(cuda=True, mps=True)) == "cuda"

    def test_then_metal(self):
        assert gen.pick_device(fake_torch(cuda=False, mps=True)) == "mps"

    def test_with_neither_it_refuses_rather_than_run_on_the_cpu(self):
        with pytest.raises(SystemExit) as refused:
            gen.pick_device(fake_torch(cuda=False, mps=False))
        assert "CPU run would take hours" in str(refused.value)


@pytest.mark.usefixtures("stand_ins")
class TestMain:
    def test_it_saves_the_image_and_says_where_model_and_seed(self, tmp_path, capsys):
        out = tmp_path / "deep" / "x.png"
        gen.main(["a prompt", "--out", str(out), "--seed", "7"])
        assert out.read_bytes() == b"png"
        assert f"saved {out.resolve()} (model {KLEIN}, seed 7)" in capsys.readouterr().out

    def test_the_model_loads_in_bf16_on_the_picked_device(self, tmp_path):
        gen.main(["p", "--out", str(tmp_path / "x.png"), "--seed", "1"])
        assert FakePipe.loaded == {
            "model": KLEIN,
            "torch_dtype": "bf16",
            "device": "cuda",
        }

    def test_the_call_gets_the_prompt_size_seed_and_klein_settings(self, tmp_path):
        gen.main(["a prompt", "--out", str(tmp_path / "x.png"), "--seed", "9", "--width", "512"])
        called = FakePipe.called
        assert (called["prompt"], called["width"], called["height"]) == ("a prompt", 512, 1024)
        assert called["generator"].seed == 9
        assert called["num_inference_steps"] == 4

    def test_steps_overrides_the_models_default(self, tmp_path):
        gen.main(["p", "--out", str(tmp_path / "x.png"), "--seed", "1", "--steps", "8"])
        assert FakePipe.called["num_inference_steps"] == 8

    def test_an_omitted_seed_is_random_and_printed(self, tmp_path, capsys):
        gen.main(["p", "--out", str(tmp_path / "x.png")])
        seed = FakePipe.called["generator"].seed
        assert 0 <= seed < 2**32
        assert f"seed {seed})" in capsys.readouterr().out

    def test_without_ref_the_call_gets_no_image(self, tmp_path):
        gen.main(["p", "--out", str(tmp_path / "x.png"), "--seed", "1"])
        assert "image" not in FakePipe.called

    def test_each_ref_is_passed_as_an_rgb_reference_image(self, tmp_path):
        refs = [tmp_path / "a.png", tmp_path / "b.png"]
        for ref in refs:
            ref.write_bytes(ref.name.encode())
        gen.main(
            [
                "p",
                "--out",
                str(tmp_path / "x.png"),
                "--seed",
                "1",
                "--ref",
                str(refs[0]),
                "--ref",
                str(refs[1]),
            ]
        )
        images = FakePipe.called["image"]
        assert [image.path for image in images] == refs
        assert {image.mode for image in images} == {"RGB"}

    def test_a_missing_ref_stops_before_the_model_loads(self, tmp_path):
        with pytest.raises(SystemExit) as refused:
            gen.main(["p", "--out", str(tmp_path / "x.png"), "--ref", str(tmp_path / "nope.png")])
        assert "nope.png" in str(refused.value)
        assert not FakePipe.loaded

    def test_the_png_records_everything_needed_to_repeat_it(self, tmp_path):
        ref = tmp_path / "a.png"
        ref.write_bytes(b"reference")
        gen.main(["a prompt", "--out", str(tmp_path / "x.png"), "--seed", "9", "--ref", str(ref)])
        settings = json.loads(FakeImage.saved_info.text["generation-settings"])
        assert settings == {
            "prompt": "a prompt",
            "model": KLEIN,
            "seed": 9,
            "width": 1024,
            "height": 1024,
            "num_inference_steps": 4,
            "guidance_scale": 1.0,
            "refs": [
                {"path": str(ref.resolve()), "sha256": hashlib.sha256(b"reference").hexdigest()}
            ],
            "diffusers": "0.39.0",
            "torch": "2.14.1",
        }
