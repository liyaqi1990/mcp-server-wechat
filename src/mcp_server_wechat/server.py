"""
微信公众号 MCP Server

为 AI Agent 提供微信公众号文章访问和管理能力的 MCP Server。
"""

import os
import sys
import json
import re
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Literal, Optional, Union, Dict, Any
from pydantic import BaseModel, Field, model_validator
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

# 添加当前目录到 Python 路径
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

from utils.api_client import wechat_client
from utils.search_client import search_client
from utils.formatters import (
    format_account_info, 
    format_article_list, 
    format_article_content,
    format_search_results,
    truncate_response
)
from utils.cache import cache_manager

# 创建 FastMCP 实例
mcp = FastMCP(
    name="WeChat Official Account MCP Server",
    instructions="A MCP server for accessing WeChat Official Account articles and content"
)


# 输入模型定义
class GetAccountInfoInput(BaseModel):
    model_config = {"extra": "forbid"}
    
    format: Literal["json", "markdown"] = Field(
        default="json",
        description="响应格式：json 返回结构化数据，markdown 返回可读文本"
    )
    
    detail: Literal["concise", "detailed"] = Field(
        default="concise",
        description="详细程度：concise 返回基本信息，detailed 返回完整统计"
    )

    @model_validator(mode='before')
    @classmethod
    def parse_json_string(cls, data: Any) -> Any:
        """解析 JSON 字符串输入"""
        if isinstance(data, str):
            try:
                parsed = json.loads(data)
                return parsed
            except json.JSONDecodeError as e:
                # 如果JSON解析失败，尝试作为单个参数处理
                print(f"JSON解析失败: {e}, 原始数据: {data}")
                pass
        return data


class ListArticlesInput(BaseModel):
    model_config = {"extra": "forbid"}
    
    offset: int = Field(
        default=0,
        ge=0,
        description="偏移量，从第几条开始获取",
        examples=[0, 10, 20]
    )
    
    count: int = Field(
        default=10,
        ge=1,
        le=20,
        description="获取数量，最多20条",
        examples=[5, 10, 20]
    )
    
    format: Literal["json", "markdown"] = Field(
        default="json",
        description="响应格式"
    )
    
    detail: Literal["concise", "detailed"] = Field(
        default="concise",
        description="详细程度"
    )

    @model_validator(mode='before')
    @classmethod
    def parse_json_string(cls, data: Any) -> Any:
        """解析 JSON 字符串输入"""
        if isinstance(data, str):
            try:
                parsed = json.loads(data)
                return parsed
            except json.JSONDecodeError as e:
                # 如果JSON解析失败，尝试作为单个参数处理
                print(f"JSON解析失败: {e}, 原始数据: {data}")
                pass
        return data


class GetArticleContentInput(BaseModel):
    model_config = {"extra": "forbid"}
    
    media_id: str = Field(
        description="文章的媒体ID，从 list_articles 获取",
        min_length=1,
        examples=["BM_Vc7hGvWUiRSqbROjwQ-qGHisVjia6tVPwl2r1NjqzjJFbkCBsZtDvSMJY8bL"]
    )
    
    format: Literal["json", "markdown"] = Field(
        default="markdown",
        description="响应格式，推荐使用 markdown 以获得更好的可读性"
    )
    
    detail: Literal["concise", "detailed"] = Field(
        default="detailed",
        description="详细程度"
    )
    
    include_html: bool = Field(
        default=False,
        description="是否包含原始HTML内容（仅在 json 格式下有效）"
    )

    @model_validator(mode='before')
    @classmethod
    def parse_json_string(cls, data: Any) -> Any:
        """解析 JSON 字符串输入"""
        if isinstance(data, str):
            try:
                parsed = json.loads(data)
                return parsed
            except json.JSONDecodeError as e:
                # 如果JSON解析失败，尝试作为单个参数处理
                print(f"JSON解析失败: {e}, 原始数据: {data}")
                pass
        return data


class SearchPublicArticlesInput(BaseModel):
    model_config = {"extra": "forbid"}
    
    query: str = Field(
        description="搜索关键词，支持多个词语组合",
        min_length=1,
        max_length=100,
        examples=["人工智能", "ChatGPT 应用", "Python 教程"]
    )
    
    account_name: Optional[str] = Field(
        default=None,
        description="指定公众号名称（可选），用于精确搜索",
        examples=["机器之心", "AI科技大本营"]
    )
    
    limit: int = Field(
        default=10,
        ge=1,
        le=20,
        description="返回结果数量"
    )
    
    format: Literal["json", "markdown"] = Field(
        default="json",
        description="响应格式"
    )
    
    detail: Literal["concise", "detailed"] = Field(
        default="concise",
        description="详细程度"
    )

    @model_validator(mode='before')
    @classmethod
    def parse_json_string(cls, data: Any) -> Any:
        """解析 JSON 字符串输入"""
        if isinstance(data, str):
            try:
                parsed = json.loads(data)
                return parsed
            except json.JSONDecodeError as e:
                # 如果JSON解析失败，尝试作为单个参数处理
                print(f"JSON解析失败: {e}, 原始数据: {data}")
                pass
        return data


class GetPublicArticleContentInput(BaseModel):
    model_config = {"extra": "forbid"}
    
    article_url: str = Field(
        description="文章URL地址，通常来自搜索结果",
        pattern=r"^https?://mp\.weixin\.qq\.com/s/",
        examples=["https://mp.weixin.qq.com/s/abcdefghijk"]
    )
    
    format: Literal["json", "markdown"] = Field(
        default="markdown",
        description="响应格式"
    )
    
    detail: Literal["concise", "detailed"] = Field(
        default="detailed",
        description="详细程度"
    )
    
    extract_images: bool = Field(
        default=False,
        description="是否提取图片链接"
    )

    @model_validator(mode='before')
    @classmethod
    def parse_json_string(cls, data: Any) -> Any:
        """解析 JSON 字符串输入"""
        if isinstance(data, str):
            try:
                parsed = json.loads(data)
                return parsed
            except json.JSONDecodeError as e:
                # 如果JSON解析失败，尝试作为单个参数处理
                print(f"JSON解析失败: {e}, 原始数据: {data}")
                pass
        return data


class ExtractWechatArticleInput(BaseModel):
    model_config = {"extra": "forbid"}

    article_url: str = Field(
        description="微信公众号文章URL，通常是 mp.weixin.qq.com/s/xxx",
        default="",
        examples=["https://mp.weixin.qq.com/s/abcdefghijk"]
    )

    include_images: bool = Field(
        default=True,
        description="是否包含图片链接"
    )

    include_metadata: bool = Field(
        default=True,
        description="是否包含元数据信息"
    )

    output_format: Literal["markdown", "json"] = Field(
        default="markdown",
        description="输出格式，第一阶段只支持 markdown"
    )

    write_to_file: bool = Field(
        default=True,
        description="是否将 content_markdown 写入 /tmp 文件"
    )

    output_path: str = Field(
        default="",
        description="可选文件路径。为空时自动生成 /tmp 下唯一文件名。非空时仅允许写入 /tmp 目录"
    )

    @model_validator(mode='before')
    @classmethod
    def parse_json_string(cls, data: Any) -> Any:
        if isinstance(data, str):
            try:
                parsed = json.loads(data)
                return parsed
            except json.JSONDecodeError:
                pass
        return data


def _validate_wechat_url(article_url: str) -> tuple:
    """验证微信文章URL格式，返回 (is_valid, error_code, error_message)"""
    if not article_url or not article_url.strip():
        return False, "INVALID_URL", "article_url 为空"
    stripped = article_url.strip()
    if "mp.weixin.qq.com" not in stripped:
        return False, "INVALID_URL", "不是有效的微信公众号文章链接，需要包含 mp.weixin.qq.com"
    if not stripped.startswith("https://mp.weixin.qq.com/s/"):
        return False, "INVALID_URL", "链接格式不正确，需要以 https://mp.weixin.qq.com/s/ 开头"
    return True, "", ""


def _preprocess_wechat_html(content_html: str) -> str:
    """
    预处理微信正文 HTML：将 data-src 等微信特有属性规范化为标准属性，
    以便 markdownify 能正确识别图片。
    同时处理微信代码块的特殊结构，确保换行和缩进保留。
    """
    from bs4 import BeautifulSoup, Tag

    soup = BeautifulSoup(content_html, "lxml")
    root = soup.find("div", class_="rich_media_content") or soup.body or soup

    # 移除 script / style
    for tag in root.find_all(["script", "style"]):
        tag.decompose()

    # 微信图片使用 data-src 而非 src，将其规范化
    for img in root.find_all("img"):
        data_src = img.get("data-src") or img.get("data-original") or ""
        if data_src:
            img["src"] = data_src

    # 微信代码块修复1：<pre> 内多个 <code> 标签之间插入换行
    # 微信用 <pre class="code-snippet__js"><code>line1</code><code>line2</code></pre>
    # markdownify 会把多个 <code> 的文本直接拼接丢换行
    # 修复：在每个 <code> 后面追加一个换行文本节点
    for pre in root.find_all("pre"):
        codes = pre.find_all("code")
        if len(codes) > 1:
            for code in codes[:-1]:
                code.append(soup.new_string("\n"))

    # 微信代码块修复2：将 <section> 模拟的代码块转为标准 <pre> 标签
    # 部分微信文章不用 <pre>，而是用 <section style="background-color: #f6f7f9; ...">
    _CODE_BG_COLORS = ["#f6f7f9", "#f5f5f5", "#f7f7f7", "#f0f0f0", "#fafafa"]

    def _is_code_block_section(el: Tag) -> bool:
        if el.name != "section":
            return False
        style = (el.get("style") or "").lower().replace(" ", "")
        if any(bg.replace(" ", "") in style for bg in _CODE_BG_COLORS):
            return True
        if "white-space:pre" in style or "white-space:pre-wrap" in style:
            return True
        return False

    code_sections = root.find_all(_is_code_block_section)
    for sec in code_sections:
        for br in sec.find_all("br"):
            br.replace_with("\n")
        text = sec.get_text()
        text = text.strip("\n")
        pre = soup.new_tag("pre")
        pre.string = text
        sec.replace_with(pre)

    return str(root)


def _postprocess_markdown(body: str) -> str:
    """
    后处理 markdownify 输出：清理微信文章特有的格式问题。
    """
    import re

    # 1. 移除微信 tracking / spacer / 1x1 等无效图片
    lines = body.split("\n")
    cleaned = []
    for line in lines:
        # 匹配 ![...](url) 格式的图片行
        m = re.match(r"^!\[.*?\]\((.*?)\)\s*$", line.strip())
        if m:
            url = m.group(1)
            low = url.lower()
            if "base64" in url:
                continue
            if any(x in low for x in ("tracking", "spacer", "1x1", "px.png")):
                continue
        cleaned.append(line)
    body = "\n".join(cleaned)

    # 2. 去重重复图片（同一 URL 只保留第一次出现）
    seen_urls: set = set()
    lines = body.split("\n")
    deduped = []
    for line in lines:
        m = re.match(r"^!\[.*?\]\((.*?)\)\s*$", line.strip())
        if m:
            url = m.group(1)
            if url in seen_urls:
                continue
            seen_urls.add(url)
        deduped.append(line)
    body = "\n".join(deduped)

    # 3. 压缩连续空行（最多保留 2 行）
    lines = body.split("\n")
    merged = []
    empty_count = 0
    for line in lines:
        if line.strip() == "":
            empty_count += 1
            if empty_count <= 2:
                merged.append(line)
        else:
            empty_count = 0
            merged.append(line)
    body = "\n".join(merged)

    # 4. 清理 markdownify 可能产生的空链接 [text]()
    body = re.sub(r"\[([^\]]*)\]\(\s*\)", r"\1", body)

    # 5. 修复微信伪列表：将 • 开头/分隔的列表项转为标准 Markdown 列表
    # 微信用 <span>•</span> + <br> 模拟列表，markdownify 会将多个 • 压到同一行
    # 策略：在非代码块区域，将 • 替换为换行 + "- "，实现列表拆分
    def _fix_bullet_lines(text: str) -> str:
        # 先将 "•" 替换为换行+列表标记，但不在代码块内操作
        parts = []
        in_code = False
        for line in text.split("\n"):
            if line.strip().startswith("```"):
                in_code = not in_code
                parts.append(line)
                continue
            if in_code:
                parts.append(line)
                continue
            # 非代码块：将行内多个 • 分隔的列表项拆成多行
            # 匹配 • 开头或中间的 •（前面不是 • 的）
            if "•" in line:
                # 将 • 替换为换行 + 列表标记
                # 先处理行首的 •
                line = re.sub(r"^(\s*)•\s*", r"\1- ", line)
                # 再处理行中的 •（前面不是换行的）
                line = re.sub(r"(?<=\S)•\s*", "\n- ", line)
                # 也处理行中独立 •（前面是空格或括号等）
                line = re.sub(r"(\s)•\s*", r"\1\n- ", line)
            parts.append(line)
        return "\n".join(parts)

    body = _fix_bullet_lines(body)

    # 6. 修复代码块中被压成单行的 ASCII 字符画（兜底逻辑）
    # 预处理阶段已将微信 section 代码块转为 <pre>，此处仅做兜底
    _BOX_CHARS = set("─│┌┐└┘┤├┬┴┼═║╔╗╚╝╠╣╦╩╬▶▼◄►←→↑↓")

    def _fix_ascii_art_line(line: str) -> str:
        box_count = sum(1 for c in line if c in _BOX_CHARS)
        if box_count < 3 or len(line) < 120:
            return line
        # 策略：按连续多个空格(>=4)后的 box-drawing 字符位置拆行
        normalized = line.replace("\u00a0", " ")
        segments = re.split(r"(?<=\S) {4,}(?=[ ┌│├└┬┴└┘═])", normalized)
        if len(segments) > 1:
            return "\n".join(s.rstrip() for s in segments)
        return line

    def _fix_code_block(block: str) -> str:
        lines = block.split("\n")
        fixed = []
        for line in lines:
            fixed.append(_fix_ascii_art_line(line))
        return "\n".join(fixed)

    result_parts = []
    in_code = False
    code_buffer = []
    for line in body.split("\n"):
        if line.strip().startswith("```"):
            if in_code:
                code_buffer.append(line)
                result_parts.append(_fix_code_block("\n".join(code_buffer)))
                code_buffer = []
                in_code = False
            else:
                if code_buffer:
                    result_parts.append("\n".join(code_buffer))
                    code_buffer = []
                code_buffer = [line]
                in_code = True
        elif in_code:
            code_buffer.append(line)
        else:
            result_parts.append(line)
    if code_buffer:
        result_parts.append("\n".join(code_buffer))
    body = "\n".join(result_parts)

    return body.strip()


def _build_inline_markdown_from_html(content_html: str, images: list) -> tuple:
    """
    将微信正文 HTML 转为 Markdown，图片原位插入。

    使用 markdownify 做主转换，保留图片去重/过滤逻辑。

    返回 (markdown_body, mode)。
    """
    from bs4 import BeautifulSoup
    from markdownify import markdownify as md, MarkdownConverter

    try:
        # 预处理：规范化微信图片属性
        preprocessed = _preprocess_wechat_html(content_html)

        # 使用 markdownify 转换
        # strip: 产生干净的文档片段而非完整 HTML 文档
        # heading_style: ATX 风格 (# 标题)
        # bullets: 使用 - 作为无序列表前缀
        body = md(
            preprocessed,
            strip=["script", "style"],
            heading_style="ATX",
            bullets="-",
            code_language="",
        )

        # 后处理：去重、过滤、清理
        body = _postprocess_markdown(body)

        if not body.strip():
            return "", "fallback"

        # 检查是否有图片
        has_images = bool(re.search(r"!\[.*?\]\(.*?\)", body))
        if not has_images:
            return body, "none"

        return body, "inline"

    except Exception:
        return "", "fallback"


def _build_markdown_content(article: dict, article_url: str, include_images: bool = True) -> tuple:
    """
    构建带 frontmatter 的 Markdown 正文。

    返回 (content_markdown, image_render_mode)。
    image_render_mode:
      inline   — 图片按 DOM 顺序插入正文
      none     — 无图片 / include_images=false
      appendix — 使用旧逻辑，图片集中末尾
      fallback — HTML 解析失败，回退旧逻辑
    """
    title = (article.get("title") or "").strip()
    author = (article.get("author") or "").strip()
    publish_time = (article.get("publish_time") or "").strip()
    content_text = article.get("content") or ""
    content_html = article.get("content_html") or ""
    images = article.get("images") or []
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 尝试 HTML 原位插入
    image_render_mode = "appendix"
    body = content_text

    if include_images and content_html.strip():
        md_body, mode = _build_inline_markdown_from_html(content_html, images)
        if md_body.strip():
            body = md_body
            image_render_mode = mode
        elif mode == "fallback":
            image_render_mode = "fallback"

    if not include_images:
        body = content_text
        image_render_mode = "none"

    lines = ["---"]
    lines.append(f'title: "{title}"')
    lines.append('source: "微信公众号"')
    lines.append(f'account: "{author}"')
    lines.append(f'author: "{author}"')
    lines.append(f'publish_time: "{publish_time}"')
    lines.append(f'original_url: "{article_url}"')
    lines.append(f'created_at: "{created_at}"')
    lines.append("---")
    lines.append("")
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"> 来源：{author}  ")
    lines.append(f"> 作者：{author}  ")
    lines.append(f"> 发布时间：{publish_time}  ")
    lines.append(f"> 原文链接：{article_url}  ")
    lines.append("")
    lines.append(body)

    # appendix 模式：末尾追加图片列表
    if image_render_mode == "appendix" and include_images and images:
        lines.append("")
        lines.append("## 图片")
        lines.append("")
        for i, img_url in enumerate(images, 1):
            lines.append(f"![图片{i}]({img_url})")
            lines.append("")

    return "\n".join(lines), image_render_mode


def _error_response(article_url: str, error_code: str, error_message: str) -> str:
    """构建结构化错误响应"""
    return json.dumps({
        "status": "failed",
        "article_url": article_url or "",
        "title": "",
        "account_name": "",
        "author": "",
        "publish_time": "",
        "content_markdown": "",
        "content_text": "",
        "images": [],
        "summary": "",
        "tags_suggestion": [],
        "error_code": error_code,
        "error_message": error_message,
        "raw_length": 0,
        "markdown_length": 0,
        "image_render_mode": "appendix",
        "write_to_file": False,
        "original_backup_file": "",
        "sha256": "",
        "file_size": 0,
        "content_for_model": "",
        "content_for_model_status": "empty"
    }, ensure_ascii=False)


def _map_exception_to_error(e: Exception) -> tuple:
    """将异常映射为 error_code 和 error_message"""
    msg = str(e)
    if "URL" in msg and ("格式" in msg or "链接" in msg or "无效" in msg):
        return "INVALID_URL", msg
    if "antiparse" in msg.lower() or "反爬" in msg or "block" in msg.lower():
        return "ANTI_CRAWL_BLOCKED", "疑似触发微信反爬机制，请稍后重试"
    if "timeout" in msg.lower() or "超时" in msg:
        return "TIMEOUT", f"请求超时：{msg}"
    if "parse" in msg.lower() or "解析" in msg:
        return "PARSE_FAILED", f"页面解析失败：{msg}"
    if "connect" in msg.lower() or "network" in msg.lower() or "fetch" in msg.lower() or "请求" in msg:
        return "FETCH_FAILED", f"网络请求失败：{msg}"
    return "UNKNOWN_ERROR", f"未知错误：{msg}"


def _safe_tmp_path(output_path: str, article_url: str) -> tuple:
    """安全生成 /tmp 文件路径，返回 (path, error_code, error_message)"""
    tmp_root = Path("/tmp").resolve()

    if not output_path:
        url_hash = hashlib.sha256(article_url.encode("utf-8")).hexdigest()[:12]
        generated = f"/tmp/obsidian-original-wechat-{url_hash}.md"
        return Path(generated), "", ""

    path = Path(output_path).expanduser().resolve()

    if path != tmp_root and tmp_root not in path.parents:
        return None, "INVALID_OUTPUT_PATH", "output_path 只允许写入 /tmp 目录。"

    return path, "", ""


def _write_content_to_file(content: str, path: Path) -> tuple:
    """将内容写入文件，返回 (success, error_code, error_message, sha256_hex, file_size)"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        encoded = content.encode("utf-8")
        path.write_bytes(encoded)
        sha = hashlib.sha256(encoded).hexdigest()
        return True, "", "", sha, len(encoded)
    except PermissionError:
        return False, "WRITE_FAILED", f"无写入权限：{path}", "", 0
    except OSError as e:
        return False, "WRITE_FAILED", f"文件写入失败：{e}", "", 0


# 工具实现
@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False
    }
)
async def get_account_info(
    format: Literal["json", "markdown"] = "json",
    detail: Literal["concise", "detailed"] = "concise"
) -> str:
    """
    获取当前配置的公众号基本信息。

    此工具用于验证微信公众号 API 配置是否正确，并获取公众号的基本信息和统计数据。
    在开始使用其他功能前，建议先调用此工具确认配置正确。

    Args:
        format: 响应格式 - "json" 返回结构化数据，"markdown" 返回可读文本
        detail: 详细程度 - "concise" 返回基本信息，"detailed" 返回完整统计

    Returns:
        格式化的公众号信息，包含名称、类型、认证状态等

    Examples:
        get_account_info(format="json", detail="concise")
        get_account_info(format="markdown", detail="detailed")

    Error Handling:
        - 配置错误：检查 WECHAT_APPID 和 WECHAT_SECRET 环境变量
        - 认证失败：确认公众号已认证并开启开发者模式
        - 网络错误：检查网络连接和防火墙设置
        - 权限不足：确认公众号类型支持 API 功能
    """
    try:
        # 清理过期缓存
        cache_manager.clear_expired()
        
        # 获取公众号信息
        account_info = await wechat_client.get_account_info()
        
        # 格式化响应
        response = format_account_info(account_info, format, detail)
        
        # 截断过长响应
        return truncate_response(response)
        
    except Exception as e:
        raise ToolError(f"""获取公众号信息失败：{str(e)}

请检查：
1. 环境变量 WECHAT_APPID 和 WECHAT_SECRET 是否正确设置
2. 公众号是否已认证并开启开发者模式
3. 服务器 IP 是否已添加到微信公众平台白名单
4. 网络连接是否正常

配置示例：
export WECHAT_APPID=your_app_id
export WECHAT_SECRET=your_app_secret""")


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True
    }
)
async def list_articles(input: ListArticlesInput) -> str:
    """
    获取公众号的图文消息列表。

    此工具用于获取当前公众号发布的图文消息列表，支持分页浏览。
    只能获取通过微信公众平台发布的永久素材。

    Args:
        offset: 偏移量，从第几条开始获取（从0开始）
        count: 获取数量，最多20条
        format: 响应格式 - "json" 或 "markdown"
        detail: 详细程度 - "concise" 返回基本信息，"detailed" 返回完整信息

    Returns:
        格式化的文章列表，包含标题、作者、链接、更新时间等

    Examples:
        list_articles(offset=0, count=10, format="json", detail="concise")
        list_articles(offset=10, count=5, format="markdown", detail="detailed")

    Error Handling:
        - 超出范围：调整 offset 和 count 参数
        - API 限制：注意每日调用次数限制（10次/天）
        - 无内容：确认公众号已发布图文消息
        - 权限不足：确认公众号支持素材管理功能
    """
    try:
        # 获取文章列表
        articles = await wechat_client.list_articles(input.offset, input.count)
        
        if not articles:
            return "未找到文章。请确认：\n1. 公众号已发布图文消息\n2. offset 参数设置正确\n3. 公众号权限正常"
        
        # 格式化响应
        response = format_article_list(articles, input.format, input.detail)
        
        # 截断过长响应
        return truncate_response(response)
        
    except Exception as e:
        raise ToolError(f"""获取文章列表失败：{str(e)}

建议：
1. 检查 offset 和 count 参数是否合理
2. 确认公众号已发布图文消息
3. 注意 API 调用限制（素材管理：10次/天）
4. 如果是新发布的文章，请稍等片刻后重试

示例：list_articles(offset=0, count=10)""")


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False
    }
)
async def get_article_content(input: GetArticleContentInput) -> str:
    """
    根据 media_id 获取文章的详细内容。

    此工具用于获取具体文章的完整内容，包括正文、作者、发布时间等详细信息。
    media_id 可以从 list_articles 工具的返回结果中获取。

    Args:
        media_id: 文章的媒体ID，从 list_articles 获取
        format: 响应格式 - "json" 或 "markdown"（推荐）
        detail: 详细程度 - "concise" 或 "detailed"
        include_html: 是否包含原始HTML内容（仅 json 格式有效）

    Returns:
        格式化的文章内容，包含标题、作者、正文、统计信息等

    Examples:
        get_article_content(media_id="BM_Vc7h...", format="markdown", detail="detailed")
        get_article_content(media_id="BM_Vc7h...", format="json", include_html=True)

    Error Handling:
        - 无效 media_id：使用 list_articles 获取正确的 media_id
        - 内容过长：自动截断，建议使用 concise 模式
        - 权限不足：确认对该文章有访问权限
        - API 限制：注意每日调用次数限制
    """
    try:
        # 获取文章内容
        article = await wechat_client.get_article_content(input.media_id)
        
        # 格式化响应
        response = format_article_content(
            article, 
            input.format, 
            input.detail, 
            input.include_html
        )
        
        # 截断过长响应
        return truncate_response(response)
        
    except Exception as e:
        raise ToolError(f"""获取文章内容失败：{str(e)}

请检查：
1. media_id 是否正确（从 list_articles 获取）
2. 文章是否存在且有访问权限
3. API 调用是否超出限制

获取 media_id 的方法：
1. 先调用 list_articles 获取文章列表
2. 从返回结果中找到目标文章的 media_id
3. 使用该 media_id 调用此工具

示例：get_article_content(media_id="正确的media_id")""")


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True
    }
)
async def search_public_articles(input: SearchPublicArticlesInput) -> str:
    """
    通过搜狗微信搜索查找公开的微信文章。

    此工具用于搜索其他公众号发布的公开文章，不需要微信 API 权限。
    搜索结果来自搜狗微信搜索，可能受到反爬限制。

    Args:
        query: 搜索关键词，支持多个词语组合
        account_name: 指定公众号名称（可选），用于精确搜索
        limit: 返回结果数量，最多20条
        format: 响应格式 - "json" 或 "markdown"
        detail: 详细程度 - "concise" 或 "detailed"

    Returns:
        格式化的搜索结果，包含标题、公众号、发布时间、链接等

    Examples:
        search_public_articles(query="人工智能", limit=10)
        search_public_articles(query="ChatGPT", account_name="机器之心", limit=5)

    Error Handling:
        - 搜索限制：等待5-10分钟后重试，减少搜索频率
        - 验证码：等待10-30分钟后重试
        - 无结果：尝试更通用的关键词或检查拼写
        - 网络错误：检查网络连接
    """
    try:
        # 搜索文章
        results = await search_client.search_articles(
            input.query, 
            input.account_name, 
            input.limit
        )
        
        if not results:
            return f"""未找到相关文章。

建议：
1. 尝试更通用的关键词："{input.query}" → "AI" 或 "技术"
2. 检查关键词拼写是否正确
3. 去掉 account_name 限制扩大搜索范围
4. 稍后重试（可能是临时限制）

搜索提示：
- 使用简短、常见的关键词
- 避免过于具体的长句
- 可以尝试同义词或相关词汇"""
        
        # 格式化响应
        response = format_search_results(results, input.format, input.detail)
        
        # 截断过长响应
        return truncate_response(response)
        
    except Exception as e:
        raise ToolError(f"""搜索公开文章失败：{str(e)}

这通常是由于：
1. 搜索频率过快 - 等待 5-10 分钟后重试
2. 触发反爬机制 - 等待 10-30 分钟后重试
3. 网络连接问题 - 检查网络设置

建议：
1. 减少搜索频率，每次搜索间隔至少 30 秒
2. 使用更具体的关键词减少搜索次数
3. 优先使用官方 API 功能（get_account_info, list_articles）
4. 如果急需搜索，可以稍后重试

示例：search_public_articles(query="简短关键词", limit=5)""")


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": False,  # 可能触发反爬
        "openWorldHint": False
    }
)
async def get_public_article_content(input: GetPublicArticleContentInput) -> str:
    """
    获取公开微信文章的详细内容。

    此工具用于获取搜索到的公开文章的完整内容。由于微信的反爬机制，
    此功能可能不稳定，建议谨慎使用。

    Args:
        article_url: 文章URL地址，通常来自 search_public_articles 的结果
        format: 响应格式 - "json" 或 "markdown"（推荐）
        detail: 详细程度 - "concise" 或 "detailed"
        extract_images: 是否提取图片链接

    Returns:
        格式化的文章内容，包含标题、作者、正文、发布时间等

    Examples:
        get_public_article_content(article_url="https://mp.weixin.qq.com/s/xxx")
        get_public_article_content(article_url="https://mp.weixin.qq.com/s/xxx", extract_images=True)

    Error Handling:
        - 链接失效：使用 search_public_articles 重新搜索
        - 访问限制：等待10-30分钟后重试
        - 内容加载失败：可能是反爬限制，建议稍后重试
        - 无效URL：确认URL格式正确
    """
    try:
        # 获取文章内容
        article = await search_client.get_article_content(input.article_url)
        
        # 如果不需要图片，移除图片信息
        if not input.extract_images and "images" in article:
            del article["images"]
        
        # 格式化响应
        response = format_article_content(article, input.format, input.detail)
        
        # 截断过长响应
        return truncate_response(response)
        
    except Exception as e:
        raise ToolError(f"""获取公开文章内容失败：{str(e)}

这是高风险操作，可能遇到以下问题：
1. 微信反爬机制 - 等待 10-30 分钟后重试
2. 文章链接失效 - 使用 search_public_articles 重新搜索
3. 访问频率限制 - 减少使用频率

建议：
1. 优先使用官方 API 功能获取自有内容
2. 如果必须获取公开内容，请：
   - 确保 URL 格式正确：https://mp.weixin.qq.com/s/xxx
   - 等待足够时间间隔（至少 2-5 分钟）
   - 准备应对访问失败的情况

替代方案：
- 使用 search_public_articles 获取文章摘要
- 手动访问文章链接获取内容
- 联系文章作者获取授权""")


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": True
    }
)
async def extract_wechat_article_to_markdown(
    input: ExtractWechatArticleInput
) -> str:
    """
    抓取公众号文章并输出结构化 Markdown。

    此工具获取公开微信公众号文章，提取正文、元数据、图片，
    输出带 YAML Frontmatter 的 Markdown 和结构化 JSON。

    与 get_public_article_content 的区别：
    - 返回结构化 JSON（含 content_markdown、content_text、元数据）
    - 不经过 format_article_content / truncate_response 截断
    - 统一错误处理，失败也返回结构化 JSON

    Args:
        article_url: 微信公众号文章URL
        include_images: 是否包含图片链接
        include_metadata: 是否包含元数据信息
        output_format: 输出格式（markdown / json）

    Returns:
        结构化 JSON，包含 content_markdown、content_text、元数据等
    """
    article_url = input.article_url.strip()

    # URL 验证
    is_valid, error_code, error_message = _validate_wechat_url(article_url)
    if not is_valid:
        return _error_response(article_url, error_code, error_message)

    # output_format 验证（P0 只支持 markdown）
    if input.output_format != "markdown":
        return _error_response(
            article_url, "UNSUPPORTED_FORMAT",
            "当前仅支持 markdown 输出格式，output_format 请传 \"markdown\""
        )

    try:
        article = await search_client.get_article_content(article_url)

        if not article:
            return _error_response(
                article_url, "PARSE_FAILED",
                "无法解析文章内容，页面可能为空或结构已变更"
            )

        title = (article.get("title") or "").strip()
        author = (article.get("author") or "").strip()
        publish_time = (article.get("publish_time") or "").strip()
        content_text = article.get("content") or ""
        images = article.get("images") or []

        # 检测内容为空或解析失败
        if not content_text.strip():
            return _error_response(
                article_url, "EMPTY_CONTENT",
                "文章正文为空，可能页面结构已变更或内容被隐藏"
            )
        if content_text.strip() == "无法获取文章内容":
            return _error_response(
                article_url, "PARSE_FAILED",
                "文章正文解析失败，无法从页面提取有效内容"
            )

        content_markdown, image_render_mode = _build_markdown_content(article, article_url, input.include_images)

        # P1：写文件逻辑
        original_backup_file = ""
        sha256_hex = ""
        file_size = 0
        write_to_file = input.write_to_file

        if write_to_file:
            if not content_markdown.strip():
                return _error_response(
                    article_url, "EMPTY_MARKDOWN",
                    "content_markdown 为空，无法写入文件"
                )

            out_path, path_err_code, path_err_msg = _safe_tmp_path(
                input.output_path, article_url
            )
            if path_err_code:
                return _error_response(article_url, path_err_code, path_err_msg)

            ok, write_err_code, write_err_msg, sha256_hex, file_size = _write_content_to_file(
                content_markdown, out_path
            )
            if not ok:
                return _error_response(article_url, write_err_code, write_err_msg)

            original_backup_file = str(out_path)

        result = {
            "status": "success",
            "article_url": article_url,
            "source_type": "wechat",
            "title": title,
            "account_name": author,
            "author": author,
            "publish_time": publish_time,
            "content_markdown": content_markdown,
            "content_text": content_text,
            "images": images if input.include_images else [],
            "summary": "",
            "tags_suggestion": [],
            "error_code": "",
            "error_message": "",
            "image_render_mode": image_render_mode,
            "raw_length": len(content_text),
            "markdown_length": len(content_markdown),
            "write_to_file": write_to_file,
            "original_backup_file": original_backup_file,
            "sha256": sha256_hex,
            "file_size": file_size,
            "content_for_model": content_text,
            "content_for_model_status": "full" if content_text else "empty"
        }

        return json.dumps(result, ensure_ascii=False)

    except Exception as e:
        error_code, error_message = _map_exception_to_error(e)
        return _error_response(article_url, error_code, error_message)


def main():
    """主函数"""
    # 默认使用 STDIO 传输协议
    mcp.run()


if __name__ == "__main__":
    main()