"""Ручной end-to-end прогон конвейера: тема -> готовый mp4.

Зачем: посмотреть, что реально производит пайплайн, без n8n и без curl.
Берёт ту же сборку сервисов, что и API (app.api.deps), значит проверяет
настоящий путь, а не игрушечный. Публикацию не трогает (dry_run).

Запуск (ключи должны быть в .env):
    python scripts/run_once.py "тема видео"
    python scripts/run_once.py "тема видео" --formula open_loop
"""

import argparse
import asyncio
import sys

from app.api.deps import get_pipeline_service
from app.domain.hook import HookFormula


async def main() -> int:
    parser = argparse.ArgumentParser(description="Один прогон конвейера shorts")
    parser.add_argument("topic", help="Тема/идея видео")
    parser.add_argument("--formula", default=None, help="Формула хука (open_loop, conflict, ...)")
    parser.add_argument("--duration", type=float, default=35.0, help="Целевая длина, сек")
    parser.add_argument(
        "--background",
        default=None,
        help="Путь к ручному AI-фону (human-in-the-loop); по умолчанию авто-выбор",
    )
    args = parser.parse_args()

    formula = HookFormula(args.formula) if args.formula else None

    pipeline = get_pipeline_service()
    result = await pipeline.run(
        topic=args.topic,
        formula=formula,
        target_duration_sec=args.duration,
        background_path=args.background,
        dry_run=True,  # сам пайплайн не публикует - это дело n8n
    )

    print("\n=== СЦЕНАРИЙ ===")
    print(f"формула: {result.script.formula.value}")
    print(f"заголовок: {result.script.title}")
    print(f"хештеги: {' '.join('#' + h for h in result.script.hashtags)}")
    print(f"video_prompt (для Seedance/Kling): {result.script.video_prompt}")
    print(f"хук: {result.script.hook_text}")
    for seg in sorted(result.script.body_segments, key=lambda s: s.order):
        print(f"  - {seg.text}  [visual: {seg.visual_cue}]")
    print(f"cta: {result.script.cta}")

    print("\n=== АРТЕФАКТЫ ===")
    print(f"озвучка:   {result.voice.audio_path}")
    print(f"фон:       {result.background.path} ({result.background.provider.value})")
    print(f"субтитры:  {result.subtitle.ass_path}")
    print(f"\nИТОГ mp4:  {result.video.path}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
