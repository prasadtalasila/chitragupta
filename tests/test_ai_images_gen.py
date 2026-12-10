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
    texts = {}

    def __init__(self, path=None):
        self.path = path
        self.mode = None
        self.on_white = False
        self.size = (8, 8)
        self.text = FakeRef.texts.get(str(path), {})

    def convert(self, mode):
        self.mode = mode
        return self


def fake_composite(background, image):
    assert background.mode == "RGBA" and image.mode == "RGBA"
    image.on_white = True
    return image


def fake_new(mode, size, color):
    assert (size, color) == ((8, 8), "white")
    canvas = FakeRef()
    canvas.mode = mode
    return canvas


def fake_pil():
    image = types.SimpleNamespace(open=FakeRef, new=fake_new, alpha_composite=fake_composite)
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
    FakeRef.texts = {}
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
    def test_defaults_are_left_for_resolve(self):
        args = gen.parse_args(["a lighthouse"])
        assert (args.prompt, args.model, args.out) == ("a lighthouse", None, Path("ai-image.png"))
        assert (args.seed, args.steps, args.width, args.height) == (None, None, None, None)
        assert (args.ref, args.source) == ([], None)

    def test_the_prompt_may_come_from_a_png(self):
        args = gen.parse_args(["--from", "old.png"])
        assert (args.prompt, args.source) == (None, Path("old.png"))

    def test_ref_repeats(self):
        assert gen.parse_args(["x", "--ref", "a.png", "--ref", "b.png"]).ref == [
            Path("a.png"),
            Path("b.png"),
        ]


def resolve(argv, record=None):
    return gen.resolve(gen.parse_args(argv), record or {})


RECORD = {
    "prompt": "an old prompt",
    "model": "some/model",
    "seed": 5,
    "width": 832,
    "height": 1184,
    "num_inference_steps": 6,
    "guidance_scale": 2.5,
    "refs": [],
    "diffusers": "0.39.0",
    "torch": "2.14.1",
}


class TestResolve:
    def test_with_no_record_the_defaults_apply(self, monkeypatch):
        monkeypatch.delenv("AI_IMAGES_MODEL", raising=False)
        job = resolve(["p"])
        assert (job["prompt"], job["model"], job["width"], job["height"]) == (
            "p",
            KLEIN,
            1024,
            1024,
        )
        assert job["sampler"] == {"num_inference_steps": 4, "guidance_scale": 1.0}
        assert job["seed"] is None and job["refs"] == []

    def test_the_environment_picks_the_model(self, monkeypatch):
        monkeypatch.setenv("AI_IMAGES_MODEL", "some/model")
        assert resolve(["x"])["model"] == "some/model"

    def test_the_flag_beats_the_environment(self, monkeypatch):
        monkeypatch.setenv("AI_IMAGES_MODEL", "some/model")
        assert resolve(["x", "--model", "other/model"])["model"] == "other/model"

    def test_the_record_beats_the_environment(self, monkeypatch):
        monkeypatch.setenv("AI_IMAGES_MODEL", "env/model")
        job = resolve([], RECORD)
        assert (job["prompt"], job["model"], job["seed"]) == ("an old prompt", "some/model", 5)
        assert (job["width"], job["height"]) == (832, 1184)
        assert job["sampler"] == {"num_inference_steps": 6, "guidance_scale": 2.5}

    def test_flags_beat_the_record(self):
        argv = ["new", "--seed", "8", "--width", "512", "--height", "768", "--steps", "9"]
        job = resolve(argv, RECORD)
        assert (job["prompt"], job["seed"], job["width"], job["height"]) == ("new", 8, 512, 768)
        assert job["sampler"] == {"num_inference_steps": 9, "guidance_scale": 2.5}

    def test_another_model_drops_the_recorded_sampler(self):
        assert resolve(["--model", KLEIN], RECORD)["sampler"] == gen.sampler_settings(KLEIN)

    def test_no_prompt_anywhere_stops(self):
        with pytest.raises(SystemExit) as refused:
            resolve([])
        assert "give a prompt" in str(refused.value)

    def test_recorded_refs_carry_their_checksums(self):
        record = {**RECORD, "refs": [{"path": "/r/a.png", "sha256": "abc"}]}
        assert resolve([], record)["refs"] == [(Path("/r/a.png"), "abc")]

    def test_ref_flags_replace_the_recorded_refs(self):
        record = {**RECORD, "refs": [{"path": "/r/a.png", "sha256": "abc"}]}
        assert resolve(["--ref", "b.png"], record)["refs"] == [(Path("b.png"), None)]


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
        assert all(image.on_white for image in images)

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


def write_record(tmp_path, record):
    source = tmp_path / "old.png"
    source.write_bytes(b"old")
    FakeRef.texts[str(source)] = {"generation-settings": json.dumps(record)}
    return source


@pytest.mark.usefixtures("stand_ins")
class TestFrom:
    def test_it_repeats_the_recorded_run(self, tmp_path):
        source = write_record(tmp_path, {**RECORD, "model": KLEIN})
        gen.main(["--from", str(source), "--out", str(tmp_path / "x.png")])
        called = FakePipe.called
        assert (called["prompt"], called["width"], called["height"]) == ("an old prompt", 832, 1184)
        assert called["generator"].seed == 5
        assert FakePipe.loaded["model"] == KLEIN

    def test_a_new_prompt_keeps_the_rest(self, tmp_path):
        source = write_record(tmp_path, RECORD)
        gen.main(["a new prompt", "--from", str(source), "--out", str(tmp_path / "x.png")])
        assert FakePipe.called["prompt"] == "a new prompt"
        assert FakePipe.called["generator"].seed == 5

    def test_the_recorded_refs_are_loaded_again(self, tmp_path):
        ref = tmp_path / "a.png"
        ref.write_bytes(b"reference")
        digest = hashlib.sha256(b"reference").hexdigest()
        source = write_record(tmp_path, {**RECORD, "refs": [{"path": str(ref), "sha256": digest}]})
        gen.main(["--from", str(source), "--out", str(tmp_path / "x.png")])
        assert [image.path for image in FakePipe.called["image"]] == [ref]

    def test_a_changed_ref_stops_before_the_model_loads(self, tmp_path):
        ref = tmp_path / "a.png"
        ref.write_bytes(b"edited since")
        source = write_record(tmp_path, {**RECORD, "refs": [{"path": str(ref), "sha256": "abc"}]})
        with pytest.raises(SystemExit) as refused:
            gen.main(["--from", str(source), "--out", str(tmp_path / "x.png")])
        assert f"{ref} has changed" in str(refused.value)
        assert not FakePipe.loaded

    def test_a_png_without_settings_stops(self, tmp_path):
        source = tmp_path / "plain.png"
        source.write_bytes(b"png")
        with pytest.raises(SystemExit) as refused:
            gen.main(["--from", str(source)])
        assert "records no generation settings" in str(refused.value)

    def test_a_missing_png_stops(self, tmp_path):
        with pytest.raises(SystemExit) as refused:
            gen.main(["--from", str(tmp_path / "gone.png")])
        assert "gone.png" in str(refused.value)

    def test_other_library_versions_are_warned_about(self, tmp_path, capsys):
        source = write_record(tmp_path, {**RECORD, "diffusers": "0.30.0"})
        gen.main(["--from", str(source), "--out", str(tmp_path / "x.png")])
        assert "diffusers 0.30.0, now 0.39.0" in capsys.readouterr().err

    def test_matching_versions_are_not_warned_about(self, tmp_path, capsys):
        source = write_record(tmp_path, RECORD)
        gen.main(["--from", str(source), "--out", str(tmp_path / "x.png")])
        assert capsys.readouterr().err == ""
