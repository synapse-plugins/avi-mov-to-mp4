"""SMB 등 원격 스토리지 소스도 file_system 소스와 같은 결과로 변환한다 (SYN-8196).

원격 스토리지의 경로 객체(``SMBPath`` 등 UPath)는 ``os.PathLike`` 가 아니다.
fsspec memory 파일시스템의 UPath 가 같은 성질을 가져 원격 소스를 대신한다.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from upath import UPath

from plugin.steps import ConvertVideoToMp4Step

pytestmark = pytest.mark.skipif(shutil.which('ffmpeg') is None, reason='ffmpeg not installed')


class Context:
    def __init__(self, organized_files: list[dict], pathlib_cwd) -> None:
        self.organized_files = organized_files
        self.pathlib_cwd = pathlib_cwd
        self.params: dict = {'extra_params': {'preset': 'ultrafast'}}

    def log(self, event: str, data: dict, file: str | None = None) -> None:
        pass


@pytest.fixture(params=['file_system', 'remote'])
def source_root(request, tmp_path: Path):
    if request.param == 'file_system':
        return tmp_path / 'source'
    return UPath(f'memory:///syn-8196/{tmp_path.name}')


def test_avi_source_converts_to_local_mp4(source_root, tmp_path: Path) -> None:
    sample = tmp_path / 'clip.avi'
    subprocess.run(
        ['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc=duration=1:size=64x48:rate=5', str(sample)],
        check=True,
    )
    source = source_root / 'video_1' / 'clip.avi'
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(sample.read_bytes())
    context = Context([{'files': {'video_1': source}, 'meta': {}}], source_root)
    step = ConvertVideoToMp4Step()

    assert not step.can_skip(context)
    result = step.execute(context)

    try:
        assert result.success, result.error
        [entry] = context.organized_files
        converted = entry['files']['video_1']
        assert isinstance(converted, Path)
        assert converted.name == 'clip.mp4'
        assert converted.stat().st_size > 0
        assert entry['meta']['origin_file_format'] == 'avi'
        if not isinstance(source_root, os.PathLike):
            assert [p.name for p in source_root.rglob('*') if p.is_file()] == ['clip.avi']
    finally:
        shutil.rmtree(context.params.get('temp_path', ''), ignore_errors=True)
