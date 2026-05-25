from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse

from app.config import get_settings
from app.diff_utils import truncate_diff
from app.llm import call_json_with_retry, call_text_with_retry, call_with_style_tool, stream_commit_message
from app.schemas import CommitJsonResponse, CommitRequest, ToolCommitResponse


app = FastAPI(title="AI Commit Message Generator")
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/")
def index() -> FileResponse:
    # 返回自定义网页界面，而不是让用户只能看 Swagger 文档。
    return FileResponse("app/static/index.html")


@app.get("/health")
def health() -> dict[str, str]:
    # 健康检查接口，方便确认服务是否启动成功。
    return {"status": "ok"}


@app.post("/commit/json", response_model=CommitJsonResponse)
def generate_commit_json(request: CommitRequest) -> CommitJsonResponse:
    settings = get_settings()
    # 所有入口都先截断 diff，避免一次请求塞入过长上下文。
    diff, truncated = truncate_diff(request.diff, settings.max_diff_chars)

    try:
        # 结构化接口：最适合后端业务使用，因为输出可以被程序稳定读取。
        return call_json_with_retry(
            diff=diff,
            scope_hint=request.scope_hint,
            truncated=truncated,
            settings=settings,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/commit/text")
def generate_commit_text(request: CommitRequest) -> dict[str, str | bool]:
    settings = get_settings()
    diff, truncated = truncate_diff(request.diff, settings.max_diff_chars)

    try:
        # 文本接口：适合理解最基础的“输入 prompt -> 模型输出文本”流程。
        message = call_text_with_retry(diff=diff, scope_hint=request.scope_hint, settings=settings)
        return {"message": message, "truncated": truncated}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/commit/stream")
def generate_commit_stream(request: CommitRequest) -> StreamingResponse:
    settings = get_settings()
    diff, _ = truncate_diff(request.diff, settings.max_diff_chars)

    def events():
        try:
            # SSE 格式要求每段数据以 data: 开头，并用空行分隔。
            for chunk in stream_commit_message(
                diff=diff,
                scope_hint=request.scope_hint,
                settings=settings,
            ):
                yield f"data: {chunk}\n\n"
            yield "event: done\ndata: [DONE]\n\n"
        except Exception as exc:
            yield f"event: error\ndata: {str(exc)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/commit/with-style", response_model=ToolCommitResponse)
def generate_commit_with_style(request: CommitRequest) -> ToolCommitResponse:
    settings = get_settings()
    diff, truncated = truncate_diff(request.diff, settings.max_diff_chars)

    try:
        # Tool Calling 接口：演示模型先决定是否调用函数，再生成最终答案。
        return call_with_style_tool(
            diff=diff,
            scope_hint=request.scope_hint,
            truncated=truncated,
            settings=settings,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
