from app.media.ffmpeg import VERTICAL_VF, encode_args, escape_filter_path


def test_escape_backslashes_and_colon():
    out = escape_filter_path(r"C:\out\subs.ass")
    assert out == "C\\:/out/subs.ass"


def test_encode_args_h264_no_audio():
    args = encode_args("out.mp4")
    assert "libx264" in args
    assert "-an" in args
    assert args[-1] == "out.mp4"


def test_vertical_vf_scale_crop_fps():
    assert "scale=1080:1920" in VERTICAL_VF
    assert "crop=1080:1920" in VERTICAL_VF
    assert "fps=30" in VERTICAL_VF
