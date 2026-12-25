from __future__ import annotations

import asyncio
import uuid
import base64
import os
import re
import secrets
import shutil
from pathlib import Path
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.config import DOCS_DIR, FFMPEG_BIN, FRONTEND_DIR, PROJECTS_DIR, STYLE_PRESETS_DIR, VIDEO_TEMPLATE_DIR, get_settings, update_env_settings
from backend.services.art_library import import_image, select_art, MAX_BYTES
from backend.services.hero_video import generate_hero_video
from backend.models import CreateProjectRequest, HeroVideoRequest, RenderRequest, ReviewShotRequest, StylePreset, UpdateShotRequest
from backend.services.llm_client import check_llm_status
from backend.services.openverse_client import (
    import_openverse_audio_to_library,
    search_openverse_audio,
    search_openverse_images,
)
from backend.services.style_extractor import (
    delete_style_preset,
    enrich_style_preset_with_vision,
    extract_style_preset_from_video,
    get_style_preset,
    list_style_presets,
    list_template_videos,
    save_style_preset,
)
from backend.services.prerender_qa import run_prerender_qa_and_heal
from backend.services.visual_engine import get_provider_health_snapshot, reset_provider_health
from backend.services.visual_review import apply_qa, run_vision_self_qa
from backend.services.pipeline import (
    _artwork,
    composition_props, invalidate_outputs, make_thumbnail, _project_language,
    create_project_record,
    list_all_projects,
    load_project,
    regenerate_shot_asset,
    render_shot_still_preview,
    run_full_production_pipeline,
    save_project,
    step1_parse_storyboard,
    step2_generate_assets,
    step3_render_video,
)
from backend.services.voice_engine import SUPPORTED_LANGUAGES, get_available_voices, get_spoken_narration
from backend.services.reference_analyzer import analyze_reference_video, _probe_video

app = FastAPI(
    title="CineBoard AI — Storyboard Documentary Studio",
    version="1.0.0",
)

# Reservations are process-local; run this local app with one worker.
_active_projects: set[str] = set()


@app.on_event("startup")
async def mark_interrupted_projects() -> None:
    for project in list_all_projects():
        if project.status in ("created", "parsing", "generating_assets", "rendering"):
            project.status = "error"
            project.progress_message = "Tác vụ bị gián đoạn khi ứng dụng dừng. Bấm Tiếp tục để khôi phục từ checkpoint."
            save_project(project)


def reserve_project(project_id: str) -> None:
    if project_id in _active_projects:
        raise HTTPException(status_code=409, detail="Dự án đang xử lý; hãy đợi tác vụ hiện tại hoàn thành.")
    _active_projects.add(project_id)


async def run_reserved(project_id: str, operation, *args, **kwargs) -> None:
    try:
        await operation(project_id, *args, **kwargs)
    except Exception as exc:
        project = load_project(project_id)
        project.status = "error"
        project.progress_message = f"Lỗi xử lý: {exc}"
        save_project(project)
    finally:
        _active_projects.discard(project_id)


def ensure_not_busy(project_id: str) -> None:
    if project_id in _active_projects:
        raise HTTPException(status_code=409, detail="Dự án đang xử lý; hãy đợi tác vụ hiện tại hoàn thành.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()] or ["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _is_authenticated(request) -> bool:
    settings = get_settings()
    if not settings.app_username and not settings.app_password and not settings.app_token:
        # Local-only development remains convenient; public deployments must
        # configure APP_TOKEN or APP_USERNAME/APP_PASSWORD.
        return request.client is not None and request.client.host in {"127.0.0.1", "::1", "localhost"}

    auth = request.headers.get("authorization", "")
    if settings.app_token and auth.startswith("Bearer "):
        return secrets.compare_digest(auth[7:].strip(), settings.app_token)
    if settings.app_username and settings.app_password and auth.startswith("Basic "):
        try:
            decoded = base64.b64decode(auth[6:].strip()).decode("utf-8")
            username, password = decoded.split(":", 1)
            return secrets.compare_digest(username, settings.app_username) and secrets.compare_digest(password, settings.app_password)
        except (ValueError, UnicodeError):
            return False
    return False


@app.middleware("http")
async def protect_api_and_media(request, call_next):
    protected = request.url.path.startswith("/api/") or request.url.path.startswith("/media/")
    public = request.url.path in {"/api/health"}
    if protected and not public and not _is_authenticated(request):
        settings = get_settings()
        if not settings.app_username and not settings.app_password and not settings.app_token and (request.client is None or request.client.host not in {"127.0.0.1", "::1", "localhost"}):
            return JSONResponse({"detail": "API chưa cấu hình xác thực trên server."}, status_code=503)
        return JSONResponse(
            {"detail": "Yêu cầu đăng nhập."},
            status_code=401,
            headers={"WWW-Authenticate": "Basic realm=\"CineBoard AI\""},
        )
    return await call_next(request)

PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
FRONTEND_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/media", StaticFiles(directory=str(PROJECTS_DIR)), name="media")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/api/health")
async def api_health() -> dict:
    llm_info = await check_llm_status()
    return {
        "ok": True,
        "llm": llm_info,
        "voices": get_available_voices(),
        "languages": SUPPORTED_LANGUAGES,
        "mflux": get_provider_health_snapshot()["providers"]["mflux"],
    }


@app.get("/api/sample-script")
async def api_sample_script() -> dict:
    sample_file = DOCS_DIR / "sample-storyboard-uss-indianapolis.md"
    content = sample_file.read_text(encoding="utf-8") if sample_file.exists() else ""
    return {"content": content}


@app.get("/api/settings")
async def api_get_settings() -> dict:
    s = get_settings()
    return {
        "LLM_PROVIDER": s.llm_provider,
        "OLLAMA_MODEL": s.ollama_model,
        "allow_runtime_settings": s.allow_runtime_settings,
        "NHUBCODE_BASE_URL": s.nhubcode_base_url,
        "NHUBCODE_MODEL": s.nhubcode_model,
        "NHUBCODE_QUOTA_URL": s.nhubcode_quota_url,
        "GEMINI_IMAGE_MODEL": s.gemini_image_model,
        "OPENAI_IMAGE_MODEL": s.openai_image_model,
        "GEMINI_VISION_MODEL": s.gemini_vision_model,
        "has_nhubcode_key": bool(s.nhubcode_api_key),
        "has_gemini_key": bool(s.gemini_api_key),
        "has_openai_key": bool(s.openai_api_key),
        "has_fal_key": bool(s.fal_key),
        "has_elevenlabs_key": bool(s.elevenlabs_api_key),
        "providers": get_provider_health_snapshot(),
    }


@app.post("/api/settings")
async def api_save_settings(payload: dict[str, str]) -> dict:
    if not get_settings().allow_runtime_settings:
        raise HTTPException(status_code=403, detail="Đã tắt cập nhật cấu hình runtime trên server.")
    if payload.get("LLM_PROVIDER", "ollama") not in {"ollama", "nhubcode"}:
        raise HTTPException(status_code=400, detail="Nhà cung cấp mô hình không hợp lệ.")
    if any("\n" in v or "\r" in v for v in payload.values()):
        raise HTTPException(status_code=400, detail="Cấu hình không được chứa ký tự xuống dòng.")
    update_env_settings(payload)
    reset_provider_health()
    return await api_get_settings()


@app.get("/api/providers/status")
async def api_providers_status() -> dict:
    return get_provider_health_snapshot()


@app.get("/api/openverse/audio")
async def api_openverse_audio(q: str = "", limit: int = 8) -> dict:
    if not q.strip():
        raise HTTPException(status_code=400, detail="Vui lòng nhập từ khóa tìm nhạc/SFX.")
    try:
        items = await search_openverse_audio(q, limit=limit)
        return {"query": q, "results": items}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/openverse/images")
async def api_openverse_images(q: str = "", limit: int = 8) -> dict:
    if not q.strip():
        raise HTTPException(status_code=400, detail="Vui lòng nhập từ khóa tìm ảnh mở.")
    try:
        items = await search_openverse_images(q, limit=limit)
        return {"query": q, "results": items}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/openverse/import-audio")
async def api_openverse_import_audio(payload: dict) -> dict:
    try:
        return await import_openverse_audio_to_library(
            url=str(payload.get("url") or ""),
            title=str(payload.get("title") or "openverse_track"),
            mood=str(payload.get("mood") or "dark_documentary"),
            attribution=str(payload.get("attribution") or ""),
            filetype=str(payload.get("filetype") or "mp3"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/projects")
async def api_list_projects() -> list[dict]:
    return [p.model_dump() for p in list_all_projects()]


@app.get("/api/projects/{project_id}")
async def api_get_project(project_id: str) -> dict:
    try:
        return load_project(project_id).model_dump()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/projects")
async def api_create_project(req: CreateProjectRequest, background_tasks: BackgroundTasks) -> dict:
    if not req.raw_input.strip():
        raise HTTPException(status_code=400, detail="Vui lòng nhập kịch bản hoặc ý tưởng.")

    try:
        proj = create_project_record(**req.model_dump(exclude={"auto_run_full_pipeline"}))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    reserve_project(proj.id)
    operation = run_full_production_pipeline if req.auto_run_full_pipeline else step1_parse_storyboard
    background_tasks.add_task(run_reserved, proj.id, operation)

    return proj.model_dump()


@app.post("/api/reference-analysis")
async def api_analyze_reference_video(
    source_url: str = Form(""),
    rights_confirmed: bool = Form(False),
    video_file: UploadFile = File(...),
) -> dict:
    """Analyse an authorised local reference file; URL is retained only as citation."""
    if not rights_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Hãy xác nhận bạn có quyền sử dụng tệp tham chiếu cho mục đích phân tích.",
        )
    if not video_file.filename:
        raise HTTPException(status_code=400, detail="Hãy chọn tệp video tham chiếu.")
    try:
        return await analyze_reference_video(video_file, source_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/projects/{project_id}/generate-assets")
async def api_generate_assets(project_id: str, background_tasks: BackgroundTasks) -> dict:
    proj = load_project(project_id)
    reserve_project(project_id)
    background_tasks.add_task(run_reserved, project_id, step2_generate_assets)
    return proj.model_dump()


@app.post("/api/projects/{project_id}/resume")
async def api_resume_project(project_id: str, background_tasks: BackgroundTasks) -> dict:
    """Resume from the last durable pipeline checkpoint."""
    proj = load_project(project_id)
    reserve_project(project_id)
    background_tasks.add_task(run_reserved, project_id, run_full_production_pipeline)
    return proj.model_dump()


@app.get("/api/projects/{project_id}/preview")
async def api_preview(project_id: str) -> dict:
    project = load_project(project_id)
    if not project.shots:
        raise HTTPException(status_code=409, detail="Chưa có phân cảnh.")
    return composition_props(project)


@app.post("/api/projects/{project_id}/render")
async def api_render_project(project_id: str, req: RenderRequest, background_tasks: BackgroundTasks) -> dict:
    proj = load_project(project_id)
    if any(s.asset_manifest.get("pending") for s in proj.shots):
        raise HTTPException(status_code=409, detail="Hãy cập nhật các cảnh đã sửa trước khi xuất.")
    reserve_project(project_id)
    if req.aspect_ratio in ("16:9", "9:16"):
        proj.aspect_ratio = req.aspect_ratio
    proj.status = "rendering"
    proj.progress_percent = 70
    proj.progress_message = f"Đang khởi động kết xuất video {proj.aspect_ratio}..."
    save_project(proj)

    background_tasks.add_task(run_reserved, project_id, step3_render_video, aspect_ratio=proj.aspect_ratio, subtitles_enabled=req.subtitles_enabled)
    return proj.model_dump()


@app.patch("/api/projects/{project_id}")
async def api_rename_project(project_id: str, payload: dict) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,80}", project_id):
        raise HTTPException(status_code=400, detail="Mã dự án không hợp lệ.")
    title = str(payload.get("title") or "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="Tên dự án không được để trống.")
    proj = load_project(project_id)
    proj.title = title[:140]
    save_project(proj)
    return {"id": project_id, "title": proj.title}


@app.delete("/api/projects/{project_id}")
async def api_delete_project(project_id: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,80}", project_id):
        raise HTTPException(status_code=400, detail="Mã dự án không hợp lệ.")
    ensure_not_busy(project_id)
    pdir = PROJECTS_DIR / project_id
    if not pdir.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án để xóa.")
    shutil.rmtree(pdir)
    return {"deleted": project_id}


@app.put("/api/projects/{project_id}/shots/{shot_id}")
async def api_update_shot(project_id: str, shot_id: str, req: UpdateShotRequest) -> dict:
    ensure_not_busy(project_id)
    proj = load_project(project_id)
    shot = next((s for s in proj.shots if s.shot_id == shot_id), None)
    if not shot:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy cảnh {shot_id}")

    if shot.review_status == "locked":
        raise HTTPException(status_code=409, detail="Mở khóa cảnh trước khi chỉnh sửa.")
    language = _project_language(proj)
    original = shot.model_copy(deep=True)
    active = req.narration_vi if language == "vi" else req.narration_en
    if active is not None and not active.strip():
        raise HTTPException(status_code=400, detail="Lời bình không thể để trống.")
    if req.scene_template is not None or req.scene_content is not None:
        if (req.scene_template or shot.scene_template) != "none" and (req.shot_type or shot.shot_type) != "2d_cinematic":
            raise HTTPException(status_code=400, detail="Mẫu dựng sẵn chỉ dành cho cảnh minh họa (2d_cinematic).")
        if req.scene_template is not None:
            shot.scene_template = req.scene_template
        if req.scene_content is not None:
            shot.scene_content = req.scene_content
        if shot.scene_template != "none":
            shot.hero_enabled = False
        labels = shot.scene_content.labels
        if shot.scene_template == "signal_network" and (len(labels) < 2 or not all(t.strip() for t in labels)):
            raise HTTPException(status_code=400, detail="Cần từ hai đến sáu nhãn mạng lưới.")
        # The illustration is kept so switching back to "none" is instant.
    if req.narration_en is not None:
        shot.narration_en = req.narration_en
    if req.narration_vi is not None:
        shot.narration_vi = req.narration_vi
    if req.art_prompt_en is not None:
        shot.art_prompt_en = req.art_prompt_en
    if req.shot_type is not None:
        shot.shot_type = req.shot_type
        if req.shot_type == "motion_graphic":
            shot.scene_template = "none"
    if req.camera_motion is not None:
        shot.camera_motion = req.camera_motion
    if req.atmosphere_vfx is not None:
        shot.atmosphere_vfx = req.atmosphere_vfx
    if req.sfx_tags is not None:
        shot.sfx_tags = req.sfx_tags

    if shot == original:
        return proj.model_dump()
    if get_spoken_narration(shot, language) != get_spoken_narration(original, language):
        shot.voice_url = shot.sfx_url = None
        if shot.scene_template == "line_art":
            if shot.visual_description_vi == get_spoken_narration(original, language):
                shot.visual_description_vi = get_spoken_narration(shot, language)
            shot.line_beats.clear()
            if req.sfx_tags is None:
                shot.sfx_tags = [tag for tag in shot.sfx_tags if tag not in {*shot.cue_phrases, "night_waves"}]
            shot.cue_phrases.clear()
        shot.word_timestamps.clear()
        shot.asset_manifest.pop("voice", None)
    if shot.sfx_tags != original.sfx_tags:
        shot.sfx_url = None
    if shot.art_prompt_en != original.art_prompt_en:
        shot.image_url = shot.hero_video_url = None
        shot.hero_enabled = False
        shot.asset_manifest.pop("image", None)
        for sub in shot.sub_shots:
            if not sub.art_prompt_en or sub.art_prompt_en == original.art_prompt_en:
                sub.art_prompt_en = shot.art_prompt_en
                sub.image_url = None
    if not shot.sfx_url:
        shot.asset_manifest.pop("sfx", None)
        shot.asset_manifest.pop("sound_version", None)
    if (not shot.voice_url or not shot.sfx_url or
            (shot.shot_type == "2d_cinematic" and shot.scene_template == "none" and not shot.image_url)):
        shot.status = "draft"
        shot.asset_manifest["pending"] = "1"
    shot.preview_url = None
    shot.review_status = "review"
    invalidate_outputs(proj)

    save_project(proj)
    return proj.model_dump()


@app.post("/api/projects/{project_id}/shots/{shot_id}/art/{index}")
async def api_replace_art(project_id: str, shot_id: str, index: int, file: UploadFile | None = File(None),
                          query: str = Form(""), online: bool = Form(False)) -> dict:
    """Replace just one picture. No TTS, storyboard regeneration or generative image request."""
    reserve_project(project_id)
    try:
        project = load_project(project_id)
        shot = next((s for s in project.shots if s.shot_id == shot_id), None)
        if not shot or shot.shot_type != "2d_cinematic" or shot.scene_template != "none":
            raise HTTPException(404, "Không có cảnh minh họa này.")
        if shot.review_status == "locked":
            raise HTTPException(409, "Mở khóa cảnh trước khi thay hình.")
        items = shot.sub_shots or [shot]
        if not 0 <= index < len(items):
            raise HTTPException(404, "Không có đoạn hình này.")
        name = f"art_{uuid.uuid4().hex}_{project.aspect_ratio.replace(':', 'x')}.png"
        dst = PROJECTS_DIR / project_id / "assets" / name
        query = " ".join(query.split()[:6])[:100]
        if file:
            source = "upload"
            raw = await file.read(MAX_BYTES + 1)
            await asyncio.to_thread(import_image, raw, dst, project.aspect_ratio)
            credit = Path(file.filename or "Ảnh tải lên").name
        else:
            used = {v for k, v in shot.asset_manifest.items() if k.startswith("credit_")}
            source, credit = await select_art(query, dst, project.aspect_ratio, online, used)
            while len(shot.image_queries) <= index:
                shot.image_queries.append("")
            shot.image_queries[index] = query
        # Explicit picks survive subsequent production retries.
        items[index].image_url = f"/media/{project_id}/assets/{name}"
        items[index].visual_source = source
        shot.asset_manifest[f"selected_{index}"] = items[index].image_url
        shot.asset_manifest[f"credit_{index}"] = credit
        shot.image_url, shot.visual_source = items[0].image_url, items[0].visual_source
        shot.asset_manifest["image"] = shot.image_url or ""
        shot.hero_enabled = False
        shot.hero_video_url = shot.preview_url = None
        shot.visual_warning = shot.error_message = ""
        shot.review_notes.clear()
        shot.review_status = "review"
        if shot.voice_url and shot.sfx_url and all(item.image_url for item in items):
            shot.status = "ready"
            shot.asset_manifest.pop("pending", None)
        else:
            shot.status = "draft"
            shot.asset_manifest["pending"] = "1"
        invalidate_outputs(project)
        save_project(project)
        return {"image": items[index].image_url, "credit": credit}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        _active_projects.discard(project_id)


@app.post("/api/projects/{project_id}/shots/{shot_id}/review")
async def api_review_shot(project_id: str, shot_id: str, req: ReviewShotRequest) -> dict:
    ensure_not_busy(project_id)
    proj = load_project(project_id)
    shot = next((s for s in proj.shots if s.shot_id == shot_id), None)
    if not shot:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy cảnh {shot_id}")
    if shot.review_status == "locked" and req.locked is None:
        raise HTTPException(status_code=409, detail="Mở khóa cảnh trước khi sửa trạng thái duyệt.")
    if req.locked is True and (shot.asset_manifest.get("pending") or shot.status != "ready"):
        raise HTTPException(status_code=409, detail="Cập nhật tài nguyên trước khi khóa.")
    if req.locked is True:
        shot.review_status = "locked"
    elif req.locked is False and shot.review_status == "locked":
        shot.review_status = "approved" if req.approved is not False else "review"
    elif req.approved is True:
        shot.review_status = "approved"
    elif req.approved is False:
        shot.review_status = "review"
    save_project(proj)
    return proj.model_dump()


@app.post("/api/projects/{project_id}/shots/{shot_id}/hero-video")
async def api_hero_video(project_id: str, shot_id: str, req: HeroVideoRequest) -> dict:
    reserve_project(project_id)
    try:
        project = load_project(project_id)
        shot = next((s for s in project.shots if s.shot_id == shot_id), None)
        if not shot:
            raise HTTPException(status_code=404, detail="Không tìm thấy cảnh.")
        if shot.review_status == "locked":
            raise HTTPException(status_code=409, detail="Hãy mở khóa cảnh trước.")
        if req.enabled:
            if shot.shot_type != "2d_cinematic" or shot.scene_template != "none" or not shot.image_url:
                raise HTTPException(status_code=400, detail="Chỉ tạo clip cho cảnh có ảnh minh họa.")
            if sum(s.hero_enabled for s in project.shots if s is not shot) >= 2:
                raise HTTPException(status_code=409, detail="Chỉ bật tối đa hai clip điểm nhấn trong một phim.")
            folder = PROJECTS_DIR / project.id / "assets"
            image = folder / Path(shot.image_url.split("?", 1)[0]).name
            if not image.is_file() or image.suffix.lower() != ".png" or image.is_symlink():
                raise HTTPException(status_code=400, detail="Không tìm thấy ảnh PNG gốc.")
            clip = image.with_suffix(".hero.mp4")
            if not clip.is_file() or shot.hero_video_url != f"/media/{project.id}/assets/{clip.name}":
                key = get_settings().fal_key
                if not req.confirm_cost or not key:
                    raise HTTPException(status_code=400, detail="Cần FAL_KEY và xác nhận chi phí trước khi gửi ảnh.")
                try:
                    await generate_hero_video(image, clip, shot.art_prompt_en or shot.visual_description_vi, key)
                except Exception as exc:
                    raise HTTPException(status_code=502, detail=(
                        "Chưa nhận được clip hợp lệ. Ảnh gốc vẫn được giữ. Kiểm tra lịch sử fal.ai trước khi thử lại."
                    )) from exc
            shot.hero_video_url = f"/media/{project.id}/assets/{clip.name}"
        invalidate_outputs(project)
        shot.preview_url = None
        shot.hero_enabled = req.enabled
        shot.review_status = "review"
        return save_project(project).model_dump()
    finally:
        _active_projects.discard(project_id)


@app.post("/api/projects/{project_id}/shots/{shot_id}/regenerate")
async def api_regenerate_shot(project_id: str, shot_id: str, target: str = "visual") -> dict:
    reserve_project(project_id)
    try:
        proj = await regenerate_shot_asset(project_id=project_id, shot_id=shot_id, target=target)
        return proj.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        _active_projects.discard(project_id)


@app.post("/api/projects/{project_id}/shots/{shot_id}/preview-still")
async def api_preview_shot_still(project_id: str, shot_id: str, frame_ratio: float = 0.5) -> dict:
    reserve_project(project_id)
    try:
        return await render_shot_still_preview(project_id=project_id, shot_id=shot_id, frame_ratio=frame_ratio)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        _active_projects.discard(project_id)


@app.post("/api/projects/{project_id}/prerender-qa")
async def api_run_prerender_qa(project_id: str) -> dict:
    """Capture fast per-shot stills, run Shift-Left Visual QA & Auto-Heal without full MP4 rendering."""
    project = load_project(project_id)
    if not project.shots:
        raise HTTPException(status_code=409, detail="Dự án chưa có phân cảnh để kiểm tra.")
    reserve_project(project_id)
    try:
        report = await run_prerender_qa_and_heal(
            project,
            composition_props,
            _artwork,
            force_stills=True,
        )
        save_project(project)
    finally:
        _active_projects.discard(project_id)
    return {"report": report, "project": project.model_dump()}


@app.post("/api/projects/{project_id}/vision-qa")
async def api_run_vision_qa(project_id: str) -> dict:
    project = load_project(project_id)
    ratio_slug = project.aspect_ratio.replace(":", "x")
    pdir = PROJECTS_DIR / project.id
    video_path = pdir / "exports" / f"video_{ratio_slug}.mp4"
    if not video_path.exists() or not project.outputs.get(project.aspect_ratio):
        raise HTTPException(status_code=404, detail="Chưa có video đã xuất để chạy Vision Self-QA.")
    qa_sheet = pdir / "exports" / f"qa_contact_sheet_{ratio_slug}.jpg"
    reserve_project(project_id)
    try:
        report = await run_vision_self_qa(video_path, qa_sheet, project=project)
    finally:
        _active_projects.discard(project_id)
    if qa_sheet.exists():
        project.outputs["qa_contact_sheet"] = f"/media/{project.id}/exports/{qa_sheet.name}"
    apply_qa(project, report)
    passed = all(v for k, v in project.quality_checks.items() if k.endswith("_ok"))
    project.status = project.pipeline_stage = "completed" if passed else "needs_review"
    project.progress_message = "Đã kiểm tra bản xuất." if passed else "Cần kiểm tra lại bản xuất."
    save_project(project)
    return {"report": report, "contact_sheet_url": project.outputs.get("qa_contact_sheet", ""), "project": project.model_dump()}


@app.get("/api/style-presets")
async def api_list_style_presets() -> dict:
    return {
        "presets": [p.model_dump() for p in list_style_presets()],
        "template_videos": list_template_videos(),
    }


@app.post("/api/templates/upload")
async def api_upload_template_video(file: UploadFile = File(...)) -> dict:
    orig_name = Path(file.filename or "template.mp4").name
    ext = Path(orig_name).suffix.lower()
    if ext not in (".mp4", ".mov", ".webm", ".mkv"):
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ video định dạng .mp4, .mov, .webm, .mkv.")
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(orig_name).stem).strip("-.") or "video-mau"
    safe_name = f"{stem[:96]}-{secrets.token_hex(6)}{ext}"
    VIDEO_TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    dest = VIDEO_TEMPLATE_DIR / safe_name
    temp = dest.with_suffix(".part")
    size = 0
    try:
        with temp.open("xb") as stream:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > 1024 ** 3:
                    raise HTTPException(status_code=413, detail="Tệp mẫu vượt giới hạn 1 GiB.")
                stream.write(chunk)
        await asyncio.to_thread(_probe_video, temp)
        os.link(temp, dest)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        temp.unlink(missing_ok=True)
    return {
        "filename": safe_name,
        "size_mb": round(size / (1024 * 1024), 2),
        "template_videos": list_template_videos(),
    }


@app.post("/api/style-presets/extract")
async def api_extract_style_preset(payload: dict) -> dict:
    filename = str(payload.get("filename") or "").strip()
    name = str(payload.get("name") or "").strip()
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Tên tệp video mẫu không hợp lệ.")
    video_path = VIDEO_TEMPLATE_DIR / filename
    if not video_path.exists():
        raise HTTPException(status_code=404, detail=f"Không tìm thấy {filename} trong thư mục video-template/.")
    try:
        preset = await asyncio.to_thread(extract_style_preset_from_video, video_path, name)
        preset = await enrich_style_preset_with_vision(preset)
        saved = save_style_preset(preset)
        preview_jpg = STYLE_PRESETS_DIR / f"{saved.id}.jpg"
        if not preview_jpg.is_file():
            try:
                subprocess.run(
                    [FFMPEG_BIN, "-y", "-ss", "5", "-i", str(video_path), "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", str(preview_jpg)],
                    capture_output=True,
                    timeout=15,
                )
            except Exception:
                pass
        data = saved.model_dump()
        if preview_jpg.is_file():
            data["preview_url"] = f"/api/style-presets/{saved.id}/preview?v={preview_jpg.stat().st_mtime_ns}"
        return data
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.patch("/api/style-presets/{preset_id}")
async def api_rename_style_preset(preset_id: str, payload: dict) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,80}", preset_id):
        raise HTTPException(status_code=400, detail="Mã preset không hợp lệ.")
    name = str(payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Tên Style không được để trống.")
    preset = get_style_preset(preset_id)
    if not preset:
        raise HTTPException(status_code=404, detail="Không tìm thấy Style.")
    preset.name = name[:100]
    saved = save_style_preset(preset)
    return saved.model_dump()


@app.get("/api/style-presets/{preset_id}/preview")
async def api_style_preset_preview(preset_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,80}", preset_id):
        raise HTTPException(status_code=400, detail="Mã preset không hợp lệ.")
    STYLE_PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    preview_jpg = STYLE_PRESETS_DIR / f"{preset_id}.jpg"
    preset = get_style_preset(preset_id)
    if not preview_jpg.is_file() and preset and preset.source_video:
        src_path = VIDEO_TEMPLATE_DIR / Path(preset.source_video).name
        if src_path.is_file():
            for ts in ("15", "5", "1"):
                try:
                    subprocess.run(
                        [FFMPEG_BIN, "-y", "-ss", ts, "-i", str(src_path), "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", str(preview_jpg)],
                        capture_output=True,
                        timeout=15,
                    )
                    if preview_jpg.is_file() and preview_jpg.stat().st_size > 1000:
                        break
                except Exception:
                    pass
    if preview_jpg.is_file() and preview_jpg.stat().st_size > 1000:
        return FileResponse(preview_jpg, media_type="image/jpeg")
    if preset_id == "dark_documentary_2d":
        line_img = FRONTEND_DIR / "line-art-preview.jpg"
        if line_img.is_file():
            return FileResponse(line_img, media_type="image/jpeg")
    if preset_id == "clean_explainer_ui":
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360">'
            '<rect width="640" height="360" fill="#f8fafc"/>'
            '<rect x="44" y="34" width="552" height="292" rx="18" fill="#ffffff" stroke="#e2e8f0" stroke-width="3"/>'
            '<rect x="76" y="66" width="128" height="26" rx="13" fill="#2563eb" opacity="0.14"/>'
            '<text x="140" y="84" text-anchor="middle" fill="#2563eb" font-family="Inter,sans-serif" font-size="13" font-weight="700">EXPLAINER UI</text>'
            '<text x="76" y="132" fill="#0f172a" font-family="Inter,sans-serif" font-size="24" font-weight="800">Clean Motion Graphic</text>'
            '<rect x="76" y="160" width="220" height="128" rx="12" fill="#f1f5f9"/>'
            '<rect x="98" y="220" width="32" height="48" rx="6" fill="#93c5fd"/>'
            '<rect x="144" y="196" width="32" height="72" rx="6" fill="#3b82f6"/>'
            '<rect x="190" y="176" width="32" height="92" rx="6" fill="#1d4ed8"/>'
            '<rect x="236" y="206" width="32" height="62" rx="6" fill="#60a5fa"/>'
            '<rect x="318" y="160" width="246" height="54" rx="10" fill="#eff6ff" stroke="#bfdbfe"/>'
            '<rect x="318" y="228" width="246" height="60" rx="10" fill="#f8fafc" stroke="#e2e8f0"/>'
            '</svg>'
        )
        return Response(content=svg, media_type="image/svg+xml")
    bg = (preset.bg_color if preset else None) or "#14191f"
    fg = (preset.text_color if preset else None) or "#f8fafc"
    accent = (preset.accent_color if preset else None) or "#8b5cf6"
    label = (preset.name if preset else preset_id)[:32].replace("&", "&amp;").replace("<", "&lt;")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360">'
        f'<rect width="640" height="360" fill="{bg}"/>'
        f'<path d="M40 270 Q200 245 320 175 T580 86" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round"/>'
        f'<circle cx="580" cy="86" r="8" fill="{fg}"/>'
        f'<text x="320" y="316" text-anchor="middle" fill="{fg}" font-family="Inter,sans-serif" font-size="22" font-weight="700">{label}</text>'
        f'</svg>'
    )
    return Response(content=svg, media_type="image/svg+xml")


@app.post("/api/style-presets")
async def api_save_style_preset(preset: StylePreset) -> dict:
    saved = save_style_preset(preset)
    return saved.model_dump()


@app.delete("/api/style-presets/{preset_id}")
async def api_delete_style_preset(preset_id: str) -> dict:
    removed = delete_style_preset(preset_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Không tìm thấy Style Preset tùy chỉnh để xóa.")
    return {"deleted": preset_id}


@app.post("/api/projects/{project_id}/thumbnail")
async def api_generate_thumbnail(project_id: str) -> dict:
    project = load_project(project_id)
    reserve_project(project_id)
    try:
        await asyncio.to_thread(make_thumbnail, project)
    finally:
        _active_projects.discard(project_id)
    save_project(project)
    return {"thumbnail_url": project.thumbnail_url, "project": project.model_dump()}


@app.get("/")
async def serve_index() -> FileResponse:
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Chưa có giao diện frontend/index.html")
    return FileResponse(str(index_file))
