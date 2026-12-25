import pytest
from pydantic import ValidationError

from app import presets
from app.engines import audio_workflows, ltx_workflow, wan_workflow
from app.schemas import GenerationCreate


@pytest.mark.parametrize("sec,frames", [(5, 121), (4, 97), (10, 241), (1, 25), (0.2, 17), (20, 481)])
def test_duration_to_frames(sec, frames):
    assert presets.duration_to_frames(sec) == frames
    assert frames % 8 == 1


@pytest.mark.parametrize("sec,frames", [(5, 81), (3, 49), (1, 17), (2.5, 41)])
def test_duration_to_frames_wan(sec, frames):
    assert presets.duration_to_frames(sec, "wan22") == frames
    assert frames % 4 == 1


@pytest.mark.parametrize("vm,mode", [("ltx25", "rapide"), ("ltx25", "standard"), ("wan22", "qualite")])
@pytest.mark.parametrize("aspect", ["16:9", "9:16"])
def test_resolutions_valid(vm, mode, aspect):
    mult = presets.mode_info(vm, mode)["multiple"]
    for r in presets.resolutions(vm, mode, aspect):
        assert r["width"] % mult == 0 and r["height"] % mult == 0
        assert (r["width"] > r["height"]) == (aspect == "16:9")
    assert presets.default_resolution(vm, mode, aspect) in [r["id"] for r in presets.resolutions(vm, mode, aspect)]


def test_estimate_matches_benchmarks():
    # Mesures réelles Phase 2 : 90 s, 102 s, 148 s (tolérance 15 %)
    assert abs(presets.estimate("ltx25", "rapide", 960, 544, 121)["seconds"] - 90) <= 14
    assert abs(presets.estimate("ltx25", "standard", 1280, 704, 121)["seconds"] - 102) <= 15
    assert abs(presets.estimate("ltx25", "standard", 1280, 704, 209)["seconds"] - 148) <= 22
    assert abs(presets.estimate("wan22", "qualite", 1280, 720, 81)["seconds"] - 447) <= 45
    assert presets.estimate("ltx25", "standard", 1920, 1088, 481)["risk"] == "tres_eleve"


@pytest.mark.parametrize("mode", ["rapide", "standard"])
@pytest.mark.parametrize("audio", [None, "dialogue.wav"])
def test_workflow_graph_is_consistent(mode, audio):
    wf = ltx_workflow.build(prompt="test prompt", width=1280, height=704, frames=121, fps=24, seed=1, mode=mode,
                            filename_prefix="t/x", audio_file=audio)
    assert ltx_workflow.check_graph(wf) == []
    assert ("35" in wf) == (mode == "standard")
    assert ("40" in wf) == (audio is not None)
    if audio:
        assert wf["19"]["inputs"]["audio"] == ["41", 0]  # audio TTS d'origine conservé
        assert "9" not in wf and "18" not in wf
    assert wf["8"]["inputs"]["width"] == (640 if mode == "standard" else 1280)


def test_workflow_rejects_bad_dimensions():
    with pytest.raises(ValueError):
        ltx_workflow.build(prompt="x" * 20, width=1280, height=736, frames=121, fps=24, seed=1, mode="standard",
                           filename_prefix="t")
    with pytest.raises(ValueError):
        ltx_workflow.build(prompt="x" * 20, width=960, height=544, frames=120, fps=24, seed=1, mode="rapide",
                           filename_prefix="t")


def test_wan_and_audio_workflows():
    wf = wan_workflow.build(prompt="a hedgehog", width=1280, height=720, frames=81, fps=16, seed=1, filename_prefix="t/w")
    assert ltx_workflow.check_graph(wf) == []
    assert wf["12"]["inputs"]["end_at_step"] == 2 and wf["13"]["inputs"]["start_at_step"] == 2
    with pytest.raises(ValueError):
        wan_workflow.build(prompt="x", width=1280, height=721, frames=81, fps=16, seed=1, filename_prefix="t")
    with pytest.raises(ValueError):
        wan_workflow.build(prompt="x", width=1280, height=720, frames=80, fps=16, seed=1, filename_prefix="t")
    for wf in (audio_workflows.music(prompt="cafe waltz", seconds=7, seed=1, filename_prefix="m"),
               audio_workflows.ambience(prompt="rain on a roof", seconds=6.4, seed=1, filename_prefix="a")):
        assert ltx_workflow.check_graph(wf) == []
    assert audio_workflows.ambience(prompt="rain.", seconds=6.4, seed=1, filename_prefix="a")["3"]["inputs"]["text"] == "rain. Length: 6 seconds"


def test_schema_validation():
    ok = GenerationCreate(prompt="Une scène de test valide")
    assert ok.mode == "standard" and ok.aspect == "16:9"
    with pytest.raises(ValidationError):
        GenerationCreate(prompt="Une scène de test valide", resolution="123x456")
    with pytest.raises(ValidationError):
        GenerationCreate(prompt="Une scène de test valide", audio_mode="dialogue")
    with pytest.raises(ValidationError):
        GenerationCreate(prompt="Une scène de test valide", audio_mode="dialogue",
                         dialogue=[{"character": "robot", "text": "Bonjour"}])
    with pytest.raises(ValidationError):
        GenerationCreate(prompt="court")
    with pytest.raises(ValidationError):
        GenerationCreate(prompt="Une scène de test valide", duration_s=25)
    # Wan 2.2 : mode, son et durée propres au modèle
    ok = GenerationCreate(prompt="Une scène de test valide", video_model="wan22", mode="qualite", audio_mode="aucun", duration_s=5)
    assert ok.resolution is None
    for bad in ({"mode": "standard"}, {"audio_mode": "natif"}, {"duration_s": 6}, {"resolution": "1280x704"}):
        with pytest.raises(ValidationError):
            GenerationCreate(**{"prompt": "Une scène de test valide", "video_model": "wan22", "mode": "qualite",
                                "audio_mode": "aucun", **bad})
