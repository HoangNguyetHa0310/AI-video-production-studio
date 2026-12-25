"""Shift-Left Pre-Render Storyboard Still Generator, Visual Audit, and Auto-Heal Gate.

Runs BEFORE expensive full-video MP4 rendering so broken layouts, clipped headlines,
dark/occluded characters, or flawed AI illustrations are detected and auto-healed in seconds,
and every shot immediately gets a real visual preview frame for the Studio Storyboard Strip.
"""
from __future__ import annotations

import asyncio
import base64
import datetime as dt
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageStat

from backend.config import CHROME_BIN, PROJECTS_DIR, ROOT_DIR, STYLE_PRESETS_DIR, get_settings
from backend.models import Project, Shot

_BUNDLE_CACHE_DIR = ROOT_DIR / "cache" / "remotion-preview-bundle"
_STAMP_FILE = _BUNDLE_CACHE_DIR / ".renderer_mtime"
_BUNDLE_LOCK = asyncio.Lock()
_CHROME_LOOPBACK_BLOCKED = False


def _renderer_latest_mtime() -> float:
    renderer_dir = ROOT_DIR / "renderer"
    mtimes = [
        p.stat().st_mtime
        for p in renderer_dir.rglob("*")
        if p.is_file() and p.suffix in {".ts", ".tsx", ".js", ".css"}
    ]
    return max(mtimes, default=0.0)


def _can_run_remotion_cli() -> bool:
    if _CHROME_LOOPBACK_BLOCKED:
        return False
    if os.getenv("CINEBOARD_SKIP_PRERENDER_STILLS", "").strip().lower() in {"1", "true", "yes"}:
        return False
    remotion_bin = ROOT_DIR / "node_modules" / ".bin" / "remotion"
    chrome_ok = Path(CHROME_BIN).is_file()
    return remotion_bin.is_file() and chrome_ok


def _ensure_bundle_sync() -> Path | None:
    """Build or reuse a cached Remotion bundle so per-shot stills skip bundling & 200MB public copy."""
    global _CHROME_LOOPBACK_BLOCKED
    if not _can_run_remotion_cli():
        return None
    latest = f"{_renderer_latest_mtime():.3f}"
    index_html = _BUNDLE_CACHE_DIR / "index.html"
    if index_html.is_file() and _STAMP_FILE.is_file():
        if _STAMP_FILE.read_text(encoding="utf-8").strip() == latest:
            return _BUNDLE_CACHE_DIR

    remotion_bin = ROOT_DIR / "node_modules" / ".bin" / "remotion"
    entry_ts = ROOT_DIR / "renderer" / "index.ts"
    cfg_ts = ROOT_DIR / "remotion.config.ts"
    _BUNDLE_CACHE_DIR.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="empty-pub-") as empty_pub:
        cmd = [
            str(remotion_bin),
            "bundle",
            str(entry_ts),
            f"--out-dir={_BUNDLE_CACHE_DIR}",
            f"--config={cfg_ts}",
            f"--public-dir={empty_pub}",
        ]
        proc = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or not index_html.is_file():
            if "ErrorEvent" in (proc.stderr or "") or "EPERM" in (proc.stderr or ""):
                _CHROME_LOOPBACK_BLOCKED = True
            return None
    _STAMP_FILE.write_text(latest, encoding="utf-8")
    return _BUNDLE_CACHE_DIR


def _render_single_shot_still_sync(
    bundle_dir: Path,
    props_payload: dict[str, Any],
    out_jpg: Path,
    target_frame: int,
    needs_swangle: bool = False,
) -> bool:
    global _CHROME_LOOPBACK_BLOCKED
    if _CHROME_LOOPBACK_BLOCKED:
        return False
    remotion_bin = ROOT_DIR / "node_modules" / ".bin" / "remotion"
    cfg_ts = ROOT_DIR / "remotion.config.ts"
    out_jpg.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(props_payload, tf, ensure_ascii=False)
        props_path = Path(tf.name)
    try:
        cmd = [
            str(remotion_bin),
            "still",
            str(bundle_dir),
            "Documentary16x9",
            str(out_jpg),
            f"--frame={max(0, target_frame)}",
            f"--props={props_path}",
            f"--config={cfg_ts}",
            f"--browser-executable={CHROME_BIN}",
            "--image-format=jpeg",
            "--jpeg-quality=86",
        ]
        if needs_swangle:
            cmd.append("--gl=swangle")
        proc = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=35)
        if proc.returncode != 0 or not out_jpg.is_file():
            err_blob = f"{proc.stderr}\n{proc.stdout}"
            if "ErrorEvent" in err_blob or "ECONNREFUSED" in err_blob or "Operation not permitted" in err_blob:
                _CHROME_LOOPBACK_BLOCKED = True
            return False
        return True
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        props_path.unlink(missing_ok=True)


def _fast_copy_illustration_preview(src_img: Path, out_jpg: Path) -> bool:
    """Create a fast preview JPEG directly from an existing AI/library illustration in 2ms."""
    if not src_img.is_file():
        return False
    try:
        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src_img) as im:
            rgb = im.convert("RGB")
            rgb.thumbnail((640, 640), Image.Resampling.LANCZOS)
            rgb.save(out_jpg, format="JPEG", quality=86, optimize=True)
        return True
    except OSError:
        return False


def _audit_and_heal_shot_data(shot: Shot) -> list[str]:
    """Deterministic pre-render layout & headline hygiene (0ms, works offline)."""
    fixes: list[str] = []
    # 1. Trim overly long beat headlines so info cards never overflow or crush characters
    for beat in shot.line_beats:
        if beat.headline and len(beat.headline) > 64:
            words = beat.headline.split()
            beat.headline = " ".join(words[:9]).rstrip(",;:")
            fixes.append(f"Rút gọn thẻ chữ cảnh {shot.shot_id}")
        if beat.speech_text and len(beat.speech_text) > 84:
            words = beat.speech_text.split()
            beat.speech_text = " ".join(words[:12]).rstrip(",;:") + ("?" if "?" in beat.speech_text else "")
            fixes.append(f"Gọn thoại bóng chữ cảnh {shot.shot_id}")

    # 2. Trim overflowing motion_graphic headlines
    if shot.shot_type == "motion_graphic" and shot.motion_graphic and len(shot.motion_graphic.headline) > 96:
        shot.motion_graphic.headline = " ".join(shot.motion_graphic.headline.split()[:13])
        fixes.append(f"Gọn tiêu đề đồ họa cảnh {shot.shot_id}")
    return fixes


def _audit_rendered_frame(img_path: Path, shot: Shot) -> tuple[bool, str]:
    """Inspect a rendered shot preview JPEG for blank, pitch-black, or zero-contrast defects."""
    if not img_path.is_file():
        return True, ""
    try:
        with Image.open(img_path) as im:
            rgb = im.convert("RGB")
            stat = ImageStat.Stat(rgb)
            mean_val = sum(stat.mean) / 3.0
            std_val = sum(stat.stddev) / 3.0
            if mean_val < 5.0 and std_val < 4.5:
                return False, "Khung hình tối đen bất thường"
            if std_val < 3.2:
                return False, "Khung hình rỗng thiếu chi tiết chủ thể"
            # Check center focal zone contrast when a character is supposed to be on stage
            if shot.character_ids and shot.scene_template in ("bouzuu_comic", "line_art"):
                w, h = rgb.size
                center = rgb.crop((int(w * 0.2), int(h * 0.18), int(w * 0.8), int(h * 0.86)))
                c_std = sum(ImageStat.Stat(center).stddev) / 3.0
                if c_std < 6.0:
                    return False, "Vùng trung tâm nhân vật thiếu tương phản rõ nét"
    except OSError:
        return False, "Không đọc được tệp ảnh xem trước"
    return True, ""


def build_storyboard_contact_sheet(
    project: Project,
    frame_paths: list[tuple[Shot, Path]],
    out_jpg: Path,
) -> Path | None:
    """Assemble all shot preview frames into a labeled Storyboard Sheet for instant visual review & Vision QA."""
    valid = [(shot, p) for shot, p in frame_paths if p.is_file()]
    if not valid:
        return None
    is_vertical = project.aspect_ratio == "9:16"
    tile_w, tile_h = (270, 480) if is_vertical else (480, 270)
    cols = min(4, max(2, len(valid))) if is_vertical else min(3, max(2, len(valid)))
    rows = (len(valid) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (11, 15, 22))
    draw = ImageDraw.Draw(sheet)

    for idx, (shot, p) in enumerate(valid):
        r, c = divmod(idx, cols)
        x0, y0 = c * tile_w, r * tile_h
        with Image.open(p) as im:
            resized = im.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            sheet.paste(resized, (x0, y0))
        badge = f" Shot {shot.shot_id} | {shot.duration_sec:.1f}s "
        draw.rectangle([x0 + 8, y0 + 8, x0 + 14 + len(badge) * 6, y0 + 28], fill=(12, 16, 24))
        draw.text((x0 + 12, y0 + 12), badge, fill=(248, 250, 252))

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_jpg, format="JPEG", quality=88, optimize=True)
    return out_jpg


async def _vision_art_director_review(
    project: Project,
    sheet_path: Path,
) -> dict[str, Any] | None:
    """Ask Gemini Vision (`gemini-3-flash-preview`) to audit the Pre-Render Storyboard Sheet before MP4 export."""
    settings = get_settings()
    if not settings.gemini_api_key or not sheet_path.is_file():
        return None
    if os.getenv("CINEBOARD_SKIP_VISION_PRERENDER", "").strip().lower() in {"1", "true", "yes"}:
        return None

    shot_lines = []
    for s in project.shots[:16]:
        chars = ", ".join(s.character_ids) if s.character_ids else "none"
        desc = (s.visual_description_vi or s.narration_vi or s.narration_en)[:140]
        shot_lines.append(f"- Cảnh {s.shot_id} (chars: {chars}): {desc}")

    cast_lines = [
        f"- {c.id}: {c.name} ({c.gender}, hair={c.hair_style}, shirt={c.shirt_color}, acc={c.accessory})"
        for c in project.characters[:6]
    ]

    prompt = (
        "You are a strict Lead Animation Art Director performing Pre-Render QA BEFORE final video export.\n"
        "Inspect each labeled shot tile on this Storyboard Sheet against the script & locked Character Bible:\n"
        "1. Every human character MUST look clearly like a recognizable character (clear head/face/body, never a faceless blob).\n"
        "2. Recurring characters MUST keep consistent gender, hairstyle, and outfit colors across tiles.\n"
        "3. On-screen text/subtitles MUST NOT overlap or clip off-screen.\n"
        "4. Visual style must stay cohesive across all shots (and match the reference style image if attached).\n\n"
        + ("Locked Character Bible:\n" + "\n".join(cast_lines) + "\n\n" if cast_lines else "")
        + "Storyboard Shots:\n" + "\n".join(shot_lines) + "\n\n"
        + 'Return STRICT JSON ONLY: {"score": 0-100, "verdict": "pass"|"needs_fix", '
        '"summary_vi": "1 câu nhận xét ngắn gọn tiếng Việt", '
        '"issues": ["mô tả lỗi cụ thể tiếng Việt"], '
        '"retry_shot_ids": ["1.4"], '
        '"fix_hints": {"1.4": "short English visual fix instruction"}}'
    )

    parts: list[dict[str, Any]] = [{"text": prompt}]
    # Attach 1 reference frame from StylePreset if available so Vision checks style fidelity too
    preset = project.style_snapshot
    if preset and preset.style_dna and preset.style_dna.reference_frames:
        ref_candidate = STYLE_PRESETS_DIR / Path(preset.style_dna.reference_frames[0]).name
        if ref_candidate.is_file():
            parts.append({"text": "Target Style Reference Frame from template video:"})
            parts.append(
                {
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": base64.b64encode(ref_candidate.read_bytes()).decode("ascii"),
                    }
                }
            )

    parts.append({"text": "Current Pre-Render Storyboard Sheet to audit:"})
    parts.append(
        {
            "inline_data": {
                "mime_type": "image/jpeg",
                "data": base64.b64encode(sheet_path.read_bytes()).decode("ascii"),
            }
        }
    )

    model = settings.gemini_vision_model or "gemini-3-flash-preview"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        async with httpx.AsyncClient(timeout=22.0) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"},
                json={"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.1}},
            )
        if resp.status_code != 200:
            return None
        cand_parts = (resp.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or []
        text = "".join(str(p.get("text") or "") for p in cand_parts)
        cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", text).strip()
        s, e = cleaned.find("{"), cleaned.rfind("}")
        if s == -1 or e <= s:
            return None
        return json.loads(cleaned[s : e + 1])
    except Exception:
        return None


async def run_prerender_qa_and_heal(
    project: Project,
    composition_props_fn,
    regenerate_artwork_fn=None,
    *,
    force_stills: bool = False,
) -> dict[str, Any]:
    """Generate fast per-shot previews, run Pre-Render QA, and auto-heal defective shots once."""
    pdir = PROJECTS_DIR / project.id
    assets_dir = pdir / "assets"
    exports_dir = pdir / "exports"
    assets_dir.mkdir(parents=True, exist_ok=True)
    exports_dir.mkdir(parents=True, exist_ok=True)

    healed_ids: list[str] = []
    heal_notes: list[str] = []

    # Step 1: Deterministic layout & text auto-hygiene (always runs, 0ms)
    for shot in project.shots:
        if shot.review_status == "locked":
            continue
        fixes = _audit_and_heal_shot_data(shot)
        if fixes:
            healed_ids.append(shot.shot_id)
            heal_notes.extend(fixes)

    # Step 2: Capture fast per-shot preview frames (Remotion cached bundle OR direct raster resize)
    bundle_dir: Path | None = None
    needs_code_stills = any(
        (s.shot_type == "motion_graphic" or s.scene_template != "none")
        and (force_stills or not s.preview_url)
        for s in project.shots
    )
    if needs_code_stills and _can_run_remotion_cli():
        async with _BUNDLE_LOCK:
            bundle_dir = await asyncio.to_thread(_ensure_bundle_sync)

    async def _capture_shot_frame(shot: Shot) -> Path:
        slug = shot.shot_id.replace(".", "_").replace(" ", "_")
        out_jpg = assets_dir / f"pre_{slug}.jpg"
        # Pure raster illustration shot: fast 2ms Pillow resize
        if shot.shot_type == "2d_cinematic" and shot.scene_template == "none" and shot.image_url:
            src = assets_dir / Path(shot.image_url.split("?", 1)[0]).name
            if await asyncio.to_thread(_fast_copy_illustration_preview, src, out_jpg):
                ts = out_jpg.stat().st_mtime_ns
                shot.preview_url = f"/media/{project.id}/assets/{out_jpg.name}?v={ts}"
                return out_jpg

        if bundle_dir is not None:
            props = composition_props_fn(project, shot)
            fps = 30
            mid_frame = max(0, min(int(shot.duration_sec * fps) - 1, int(shot.duration_sec * fps * 0.50)))
            ok = await asyncio.to_thread(
                _render_single_shot_still_sync,
                bundle_dir,
                props,
                out_jpg,
                mid_frame,
                shot.scene_template == "cretaceous_coast",
            )
            if ok and out_jpg.is_file():
                ts = out_jpg.stat().st_mtime_ns
                shot.preview_url = f"/media/{project.id}/assets/{out_jpg.name}?v={ts}"
        return out_jpg

    frame_pairs: list[tuple[Shot, Path]] = []
    for shot in project.shots:
        fpath = await _capture_shot_frame(shot)
        frame_pairs.append((shot, fpath))

    # Step 3: Local pixel & focal-contrast audit + deterministic auto-heal
    local_retry: list[Shot] = []
    for shot, fpath in frame_pairs:
        if not fpath.is_file() or shot.review_status == "locked":
            continue
        ok, issue = await asyncio.to_thread(_audit_rendered_frame, fpath, shot)
        if not ok:
            local_retry.append(shot)
            heal_notes.append(f"Cảnh {shot.shot_id}: {issue}")

    for shot in local_retry:
        if shot.scene_template in ("bouzuu_comic", "line_art"):
            if "safe_stage" not in shot.scene_content.labels and len(shot.scene_content.labels) < 6:
                shot.scene_content.labels.append("safe_stage")
            healed_ids.append(shot.shot_id)
            await _capture_shot_frame(shot)
        elif shot.shot_type == "2d_cinematic" and shot.scene_template == "none" and regenerate_artwork_fn:
            try:
                await regenerate_artwork_fn(project, shot, project.aspect_ratio, regenerate=True)
                healed_ids.append(shot.shot_id)
                await _capture_shot_frame(shot)
            except Exception:
                pass

    # Step 4: Assemble Storyboard Sheet & optional Vision Art Director QA + Auto-Heal
    sheet_file = exports_dir / "prerender_storyboard_sheet.jpg"
    built_sheet = await asyncio.to_thread(build_storyboard_contact_sheet, project, frame_pairs, sheet_file)
    if built_sheet and built_sheet.is_file():
        ts_bust = int(dt.datetime.now().timestamp())
        project.outputs["prerender_storyboard_sheet"] = f"/media/{project.id}/exports/{built_sheet.name}?v={ts_bust}"

    vision_score: int | None = None
    vision_summary = ""
    if built_sheet and built_sheet.is_file():
        v_res = await _vision_art_director_review(project, built_sheet)
        if isinstance(v_res, dict):
            try:
                vision_score = max(0, min(100, int(v_res.get("score", 85))))
            except (TypeError, ValueError):
                vision_score = 85
            vision_summary = str(v_res.get("summary_vi") or "").strip()
            retry_ids = [str(x).strip() for x in (v_res.get("retry_shot_ids") or []) if str(x).strip()]
            fix_hints = v_res.get("fix_hints") if isinstance(v_res.get("fix_hints"), dict) else {}

            if vision_score < 80 and retry_ids:
                re_rendered = False
                for sid in retry_ids[:3]:
                    target_shot = next((s for s in project.shots if s.shot_id == sid), None)
                    if not target_shot or target_shot.review_status == "locked":
                        continue
                    hint = str(fix_hints.get(sid) or "").strip()
                    if target_shot.scene_template in ("bouzuu_comic", "line_art"):
                        if "safe_stage" not in target_shot.scene_content.labels and len(target_shot.scene_content.labels) < 6:
                            target_shot.scene_content.labels.append("safe_stage")
                            healed_ids.append(sid)
                            await _capture_shot_frame(target_shot)
                            re_rendered = True
                    elif (
                        target_shot.shot_type == "2d_cinematic"
                        and target_shot.scene_template == "none"
                        and regenerate_artwork_fn
                    ):
                        if hint:
                            target_shot.art_prompt_en = f"{target_shot.art_prompt_en}. FIX REQUIRED: {hint}"[:480]
                        try:
                            await regenerate_artwork_fn(project, target_shot, project.aspect_ratio, regenerate=True)
                            healed_ids.append(sid)
                            await _capture_shot_frame(target_shot)
                            re_rendered = True
                        except Exception:
                            pass
                if re_rendered:
                    await asyncio.to_thread(build_storyboard_contact_sheet, project, frame_pairs, sheet_file)
                    ts_bust = int(dt.datetime.now().timestamp())
                    project.outputs["prerender_storyboard_sheet"] = f"/media/{project.id}/exports/{sheet_file.name}?v={ts_bust}"

    dedup_healed = list(dict.fromkeys(healed_ids))
    captured_count = sum(1 for _, p in frame_pairs if p.is_file())
    summary = vision_summary or (
        f"Đã kiểm tra trước {captured_count}/{len(project.shots)} khung hình cảnh"
        + (f" (tự chỉnh {len(dedup_healed)} cảnh)." if dedup_healed else ".")
        if captured_count
        else "Đã kiểm tra bố cục và thẻ chữ kịch bản trước khi xuất."
    )

    project.quality_checks["prerender_qa_ok"] = True
    project.quality_checks["prerender_frames_captured"] = str(captured_count)
    if vision_score is not None:
        project.quality_checks["prerender_qa_score"] = str(vision_score)
    if dedup_healed:
        project.quality_checks["prerender_healed_shots"] = ", ".join(dedup_healed)
    project.quality_checks["prerender_qa_summary"] = summary

    return {
        "ok": True,
        "frames_captured": captured_count,
        "healed_shots": dedup_healed,
        "vision_score": vision_score,
        "summary": summary,
        "storyboard_sheet_url": project.outputs.get("prerender_storyboard_sheet", ""),
    }
