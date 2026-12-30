import datetime
import json
import os
import re
import shutil
from typing import Any, Dict, List, Optional, Set
from app.core.memory import memory_manager

MANIFEST_WORKS_FILE = ".rabbit_works_manifest.json"
MANIFEST_CHAPTERS_FILE = ".rabbit_sync_manifest.json"
VIDEO_SYNC_SUBDIR = "短视频分镜"
MANIFEST_VIDEO_WORKS_FILE = ".rabbit_video_works_manifest.json"
MANIFEST_VIDEO_CHAPTERS_FILE = ".rabbit_video_sync_manifest.json"
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


class LocalSyncManager:
    """
    本地目录同步管理器
    将数据库中的作品设定与正文章节按清晰目录结构同步到本地电脑文件夹
    """

    @staticmethod
    def get_default_sync_dir() -> str:
        return os.path.join(os.path.expanduser("~"), "Documents", "RabbitWorks")

    @staticmethod
    def sanitize_name(name: str, fallback: str = "未命名") -> str:
        """清理 Windows/macOS/Linux 非法文件名字符"""
        cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (name or "").strip())
        cleaned = cleaned.strip(" .")
        if not cleaned or cleaned.upper() in WINDOWS_RESERVED_NAMES:
            return fallback
        return cleaned[:80]

    @staticmethod
    def _read_json_file(path: str, default: Any) -> Any:
        if not os.path.isfile(path):
            return default
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    @staticmethod
    def _write_json_file(path: str, data: Any):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def get_sync_settings(self) -> Dict[str, Any]:
        """读取本地同步配置"""
        default_dir = self.get_default_sync_dir()
        sync_dir = (memory_manager.get_system_setting("sync_dir", "") or default_dir).strip()
        auto_sync = memory_manager.get_system_setting("sync_auto", "false").lower() == "true"
        file_format = memory_manager.get_system_setting("sync_format", "md")
        if file_format not in ("md", "txt"):
            file_format = "md"

        return {
            "sync_dir": sync_dir,
            "auto_sync": auto_sync,
            "file_format": file_format,
            "default_dir": default_dir,
            "dir_exists": os.path.isdir(sync_dir) if sync_dir else False,
        }

    def update_sync_settings(
        self, sync_dir: str, auto_sync: bool = True, file_format: str = "md"
    ) -> Dict[str, Any]:
        """更新并校验本地同步目录配置"""
        normalized_dir = os.path.abspath(os.path.expanduser(sync_dir.strip()))
        fmt = file_format if file_format in ("md", "txt") else "md"
        os.makedirs(normalized_dir, exist_ok=True)

        memory_manager.set_system_setting("sync_dir", normalized_dir)
        memory_manager.set_system_setting("sync_auto", "true" if auto_sync else "false")
        memory_manager.set_system_setting("sync_format", fmt)

        return self.get_sync_settings()

    def _format_work_meta(self, work: Dict[str, Any], ext: str) -> str:
        title = work.get("title") or "未命名作品"
        genre = work.get("genre") or "未指定"
        target_words = work.get("target_words") or 0
        summary = work.get("summary") or "暂无"
        outline = work.get("outline") or "暂无"

        if ext == "md":
            return (
                f"# 《{title}》作品设定与大纲\n\n"
                f"- **体裁**：{genre}\n"
                f"- **目标字数**：{target_words:,} 字\n\n"
                f"## 作品简介 / 世界观\n\n{summary}\n\n"
                f"## 故事大纲\n\n{outline}\n"
            )
        return (
            f"《{title}》作品设定与大纲\n"
            f"==============================\n"
            f"体裁：{genre}\n"
            f"目标字数：{target_words:,} 字\n\n"
            f"[作品简介 / 世界观]\n{summary}\n\n"
            f"[故事大纲]\n{outline}\n"
        )

    def _format_chapter_content(self, chapter: Dict[str, Any], ext: str) -> str:
        title = chapter.get("title") or "未命名章节"
        content = chapter.get("content") or ""
        if ext == "md":
            stripped = content.lstrip()
            if stripped.startswith("# "):
                return content
            return f"# {title}\n\n{content}\n"
        return f"{title}\n==============================\n\n{content}\n"

    def _ensure_sync_dir(self, sync_dir: Optional[str] = None) -> str:
        settings = self.get_sync_settings()
        target_dir = (sync_dir or settings["sync_dir"] or "").strip()
        if not target_dir:
            raise ValueError("尚未设置本地同步目录")
        resolved = os.path.abspath(os.path.expanduser(target_dir))
        os.makedirs(resolved, exist_ok=True)
        return resolved

    def sync_work(self, work_id: str) -> Dict[str, Any]:
        """将单部作品及其所有正文章节同步到本地目录"""
        work = memory_manager.get_work(work_id)
        if not work:
            raise ValueError(f"作品 {work_id} 不存在")

        settings = self.get_sync_settings()
        root_dir = self._ensure_sync_dir(settings["sync_dir"])
        ext = settings["file_format"]

        works_manifest_path = os.path.join(root_dir, MANIFEST_WORKS_FILE)
        works_manifest: Dict[str, str] = self._read_json_file(works_manifest_path, {})

        folder_name = self.sanitize_name(work["title"], fallback=f"作品_{work_id[:8]}")
        # 避免不同作品同名冲突，若已被另一 work_id 占用则附带短 ID
        for wid, wfolder in works_manifest.items():
            if wid != work_id and wfolder == folder_name:
                folder_name = f"{folder_name}_{work_id[:6]}"
                break

        old_folder_name = works_manifest.get(work_id)
        work_dir = os.path.join(root_dir, folder_name)

        # 若作品重命名，迁移旧目录名
        if old_folder_name and old_folder_name != folder_name:
            old_dir = os.path.join(root_dir, old_folder_name)
            if os.path.isdir(old_dir) and not os.path.exists(work_dir):
                os.rename(old_dir, work_dir)

        os.makedirs(work_dir, exist_ok=True)
        works_manifest[work_id] = folder_name
        self._write_json_file(works_manifest_path, works_manifest)

        written_files: List[str] = []

        # 1. 写入作品设定文件
        meta_filename = f"00_作品设定与大纲.{ext}"
        meta_path = os.path.join(work_dir, meta_filename)
        with open(meta_path, "w", encoding="utf-8") as f:
            f.write(self._format_work_meta(work, ext))
        written_files.append(meta_path)

        # 如果切换了格式 (.md <-> .txt)，清理旧格式的 00 文件
        other_ext = "txt" if ext == "md" else "md"
        stale_meta = os.path.join(work_dir, f"00_作品设定与大纲.{other_ext}")
        if os.path.isfile(stale_meta):
            os.remove(stale_meta)

        # 2. 写入所有正文章节，并使用清单管理已删除/重命名的旧章节文件
        chap_manifest_path = os.path.join(work_dir, MANIFEST_CHAPTERS_FILE)
        old_chap_manifest: Dict[str, str] = self._read_json_file(chap_manifest_path, {})
        new_chap_manifest: Dict[str, str] = {}

        chapters = memory_manager.list_chapters(work_id=work_id)
        used_filenames = {meta_filename}

        for idx, ch in enumerate(chapters, start=1):
            safe_title = self.sanitize_name(ch["title"], fallback=f"第{idx}章")
            base_name = f"{idx:02d}_{safe_title}"
            filename = f"{base_name}.{ext}"
            if filename in used_filenames:
                filename = f"{base_name}_{ch['id'][:6]}.{ext}"
            used_filenames.add(filename)

            file_path = os.path.join(work_dir, filename)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(self._format_chapter_content(ch, ext))

            new_chap_manifest[ch["id"]] = filename
            written_files.append(file_path)

        # 删除已经不在当前章节列表或已改名的旧同步文件
        active_filenames = set(new_chap_manifest.values())
        for old_fname in old_chap_manifest.values():
            if old_fname not in active_filenames:
                old_fpath = os.path.join(work_dir, old_fname)
                if os.path.isfile(old_fpath):
                    try:
                        os.remove(old_fpath)
                    except OSError:
                        pass

        self._write_json_file(chap_manifest_path, new_chap_manifest)

        return {
            "work_id": work_id,
            "work_title": work["title"],
            "work_dir": work_dir,
            "synced_chapters": len(chapters),
            "files": written_files,
        }

    def sync_all(self) -> Dict[str, Any]:
        """将全部作品与章节同步到本地目录"""
        settings = self.get_sync_settings()
        root_dir = self._ensure_sync_dir(settings["sync_dir"])

        works = memory_manager.list_works()
        active_work_ids = {w["id"] for w in works}

        # 清理已被删除作品的同步记录目录（仅清理清单追踪且无额外文件的文件夹）
        works_manifest_path = os.path.join(root_dir, MANIFEST_WORKS_FILE)
        works_manifest: Dict[str, str] = self._read_json_file(works_manifest_path, {})
        for old_wid, old_folder in list(works_manifest.items()):
            if old_wid not in active_work_ids:
                self._cleanup_removed_work_dir(os.path.join(root_dir, old_folder))
                works_manifest.pop(old_wid, None)
        self._write_json_file(works_manifest_path, works_manifest)

        details: List[Dict[str, Any]] = []
        total_chapters = 0
        for w in works:
            res = self.sync_work(w["id"])
            details.append(res)
            total_chapters += res["synced_chapters"]

        return {
            "sync_dir": root_dir,
            "file_format": settings["file_format"],
            "synced_works": len(works),
            "synced_chapters": total_chapters,
            "details": details,
        }

    def _cleanup_removed_work_dir(self, work_dir: str):
        """安全移除被删除作品的同步文件（仅删除同步生成的文件）"""
        if not os.path.isdir(work_dir):
            return
        chap_manifest_path = os.path.join(work_dir, MANIFEST_CHAPTERS_FILE)
        chap_manifest = self._read_json_file(chap_manifest_path, {})
        for fname in chap_manifest.values():
            fpath = os.path.join(work_dir, fname)
            if os.path.isfile(fpath):
                try:
                    os.remove(fpath)
                except OSError:
                    pass
        for meta_name in ("00_作品设定与大纲.md", "00_作品设定与大纲.txt", MANIFEST_CHAPTERS_FILE):
            mpath = os.path.join(work_dir, meta_name)
            if os.path.isfile(mpath):
                try:
                    os.remove(mpath)
                except OSError:
                    pass
        try:
            if not os.listdir(work_dir):
                os.rmdir(work_dir)
        except OSError:
            pass

    def auto_sync_work_if_enabled(self, work_id: str):
        """若开启自动同步，则将作品最新内容实时写入本地目录"""
        try:
            settings = self.get_sync_settings()
            if settings["auto_sync"] and settings["sync_dir"]:
                self.sync_work(work_id)
        except Exception as e:
            print(f"[LocalSync] 自动同步作品 {work_id} 失败: {e}")

    def auto_sync_delete_work_if_enabled(self, work_id: str):
        """若开启自动同步，作品删除时清理对应同步文件夹"""
        try:
            settings = self.get_sync_settings()
            if not (settings["auto_sync"] and settings["sync_dir"]):
                return
            root_dir = settings["sync_dir"]
            works_manifest_path = os.path.join(root_dir, MANIFEST_WORKS_FILE)
            works_manifest: Dict[str, str] = self._read_json_file(works_manifest_path, {})
            folder_name = works_manifest.pop(work_id, None)
            if folder_name:
                self._cleanup_removed_work_dir(os.path.join(root_dir, folder_name))
                self._write_json_file(works_manifest_path, works_manifest)
            self.delete_video_work_dir(work_id)
        except Exception as e:
            print(f"[LocalSync] 清理删除作品 {work_id} 同步目录失败: {e}")

    # ============================================================
    # 短视频分镜提示词 · 本地自动同步与清理（独立子目录 短视频分镜/，P-6/P-7/P-8）
    # ============================================================

    def _ensure_video_root_dir(self, sync_dir: Optional[str] = None) -> str:
        root_dir = self._ensure_sync_dir(sync_dir)
        video_root = os.path.join(root_dir, VIDEO_SYNC_SUBDIR)
        os.makedirs(video_root, exist_ok=True)
        return video_root

    @staticmethod
    def _format_video_script_md(record: Dict[str, Any]) -> str:
        work_title = record.get("work_title") or "未命名作品"
        chap_title = record.get("chapter_title") or "未命名章节"
        updated_ts = record.get("updated_at") or 0
        time_str = (
            datetime.datetime.fromtimestamp(updated_ts).strftime("%Y-%m-%d %H:%M")
            if updated_ts
            else datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        )
        req_shots = int(record.get("requested_shot_count") or record.get("shot_count") or 15)
        actual_shots = int(record.get("shot_count") or 0)
        model = record.get("model") or "默认模型"
        duration = record.get("shot_duration") or "5~8 秒"
        style = record.get("video_style") or "写实电影感"
        raw_md = (record.get("raw_markdown") or "").strip()

        header = (
            f"# 《{work_title}》· {chap_title} · 短视频分镜提示词\n"
            f"> 生成时间：{time_str} ｜ 设定 {req_shots} 镜（实际 {actual_shots} 镜）"
            f" ｜ 模型：{model} ｜ 时长：{duration} ｜ 基调：{style}\n\n"
        )
        return header + raw_md + "\n"

    def _resolve_video_work_dir(
        self, video_root: str, work_id: str, work_title: str
    ) -> str:
        works_manifest_path = os.path.join(video_root, MANIFEST_VIDEO_WORKS_FILE)
        works_manifest: Dict[str, str] = self._read_json_file(works_manifest_path, {})

        folder_name = self.sanitize_name(work_title, fallback=f"作品_{work_id[:8]}")
        for wid, wfolder in works_manifest.items():
            if wid != work_id and wfolder == folder_name:
                folder_name = f"{folder_name}_{work_id[:6]}"
                break

        old_folder = works_manifest.get(work_id)
        work_dir = os.path.join(video_root, folder_name)
        if old_folder and old_folder != folder_name:
            old_dir = os.path.join(video_root, old_folder)
            if os.path.isdir(old_dir) and not os.path.exists(work_dir):
                os.rename(old_dir, work_dir)

        os.makedirs(work_dir, exist_ok=True)
        works_manifest[work_id] = folder_name
        self._write_json_file(works_manifest_path, works_manifest)
        return work_dir

    def sync_video_script(
        self, chapter_id: str, user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """将单章短视频分镜提示词落盘到 <sync_dir>/短视频分镜/<书名>/<序号>_<章节名>_分镜.md"""
        record = memory_manager.get_video_script_for_sync(
            chapter_id=chapter_id, user_id=user_id
        )
        if not record:
            raise ValueError("该章节尚未生成分镜提示词或不存在")

        settings = self.get_sync_settings()
        root_dir = self._ensure_sync_dir(settings["sync_dir"])
        video_root = os.path.join(root_dir, VIDEO_SYNC_SUBDIR)
        os.makedirs(video_root, exist_ok=True)

        work_id = record["work_id"]
        work_dir = self._resolve_video_work_dir(
            video_root, work_id, record["work_title"]
        )

        # 计算章节在作品中的序号
        chapters = memory_manager.list_chapters(work_id=work_id, user_id=user_id)
        seq_no = 1
        for idx, ch in enumerate(chapters, start=1):
            if ch["id"] == chapter_id:
                seq_no = idx
                break

        chap_manifest_path = os.path.join(work_dir, MANIFEST_VIDEO_CHAPTERS_FILE)
        chap_manifest: Dict[str, str] = self._read_json_file(chap_manifest_path, {})

        safe_title = self.sanitize_name(
            record["chapter_title"], fallback=f"第{seq_no}章"
        )
        filename = f"{seq_no:02d}_{safe_title}_分镜.md"
        for cid, fname in chap_manifest.items():
            if cid != chapter_id and fname == filename:
                filename = f"{seq_no:02d}_{safe_title}_{chapter_id[:6]}_分镜.md"
                break

        old_filename = chap_manifest.get(chapter_id)
        file_path = os.path.join(work_dir, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(self._format_video_script_md(record))

        if old_filename and old_filename != filename:
            old_path = os.path.join(work_dir, old_filename)
            if os.path.isfile(old_path):
                try:
                    os.remove(old_path)
                except OSError:
                    pass

        chap_manifest[chapter_id] = filename
        self._write_json_file(chap_manifest_path, chap_manifest)

        return {
            "work_id": work_id,
            "chapter_id": chapter_id,
            "file_path": file_path,
            "sync_dir": root_dir,
            "video_dir": video_root,
        }

    def sync_video_all(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        """批量将当前用户所有已生成的分镜脚本同步到 <sync_dir>/短视频分镜/ 并清理孤立文件"""
        settings = self.get_sync_settings()
        root_dir = self._ensure_sync_dir(settings["sync_dir"])
        video_root = os.path.join(root_dir, VIDEO_SYNC_SUBDIR)
        os.makedirs(video_root, exist_ok=True)

        records = memory_manager.list_all_video_scripts_for_sync(user_id=user_id)
        active_by_work: Dict[str, Set[str]] = {}
        files: List[str] = []

        for rec in records:
            res = self.sync_video_script(rec["chapter_id"], user_id=user_id)
            files.append(res["file_path"])
            active_by_work.setdefault(rec["work_id"], set()).add(rec["chapter_id"])

        # 仅清理 manifest 登记过的已失效文件，绝不碰用户手动放进去的文件
        works_manifest_path = os.path.join(video_root, MANIFEST_VIDEO_WORKS_FILE)
        works_manifest: Dict[str, str] = self._read_json_file(works_manifest_path, {})
        for wid, folder_name in list(works_manifest.items()):
            wdir = os.path.join(video_root, folder_name)
            if wid not in active_by_work:
                self._cleanup_video_work_dir_files(wdir)
                works_manifest.pop(wid, None)
            elif os.path.isdir(wdir):
                cpath = os.path.join(wdir, MANIFEST_VIDEO_CHAPTERS_FILE)
                cman = self._read_json_file(cpath, {})
                changed = False
                for cid, fname in list(cman.items()):
                    if cid not in active_by_work[wid]:
                        fpath = os.path.join(wdir, fname)
                        if os.path.isfile(fpath):
                            try:
                                os.remove(fpath)
                            except OSError:
                                pass
                        cman.pop(cid, None)
                        changed = True
                if changed:
                    self._write_json_file(cpath, cman)
        self._write_json_file(works_manifest_path, works_manifest)

        return {
            "sync_dir": root_dir,
            "video_dir": video_root,
            "synced_chapters": len(files),
            "files": files,
        }

    def get_synced_video_chapter_ids(self) -> Set[str]:
        """扫描短视频同步 manifest，返回本地真实存在分镜文件的 chapter_id 集合"""
        synced: Set[str] = set()
        try:
            settings = self.get_sync_settings()
            root_dir = (settings.get("sync_dir") or "").strip()
            if not root_dir:
                return synced
            video_root = os.path.join(root_dir, VIDEO_SYNC_SUBDIR)
            if not os.path.isdir(video_root):
                return synced
            works_manifest = self._read_json_file(
                os.path.join(video_root, MANIFEST_VIDEO_WORKS_FILE), {}
            )
            for folder_name in works_manifest.values():
                wdir = os.path.join(video_root, folder_name)
                if not os.path.isdir(wdir):
                    continue
                cman = self._read_json_file(
                    os.path.join(wdir, MANIFEST_VIDEO_CHAPTERS_FILE), {}
                )
                for cid, fname in cman.items():
                    if os.path.isfile(os.path.join(wdir, fname)):
                        synced.add(cid)
        except Exception:
            pass
        return synced

    def _cleanup_video_work_dir_files(self, work_dir: str) -> List[str]:
        """仅删除短视频分镜 manifest 中记录的文件；空目录则顺手移除"""
        cleaned: List[str] = []
        if not os.path.isdir(work_dir):
            return cleaned
        cpath = os.path.join(work_dir, MANIFEST_VIDEO_CHAPTERS_FILE)
        cman = self._read_json_file(cpath, {})
        for fname in cman.values():
            fpath = os.path.join(work_dir, fname)
            if os.path.isfile(fpath):
                try:
                    os.remove(fpath)
                    cleaned.append(fpath)
                except OSError:
                    pass
        if os.path.isfile(cpath):
            try:
                os.remove(cpath)
            except OSError:
                pass
        try:
            if not os.listdir(work_dir):
                os.rmdir(work_dir)
        except OSError:
            pass
        return cleaned

    def delete_video_script_file(self, work_id: str, chapter_id: str) -> List[str]:
        """清理某章在本地短视频分镜目录中生成的 md 文件"""
        cleaned: List[str] = []
        try:
            settings = self.get_sync_settings()
            root_dir = (settings.get("sync_dir") or "").strip()
            if not root_dir:
                return cleaned
            video_root = os.path.join(root_dir, VIDEO_SYNC_SUBDIR)
            wman_path = os.path.join(video_root, MANIFEST_VIDEO_WORKS_FILE)
            wman: Dict[str, str] = self._read_json_file(wman_path, {})
            folder_name = wman.get(work_id)
            if not folder_name:
                return cleaned
            wdir = os.path.join(video_root, folder_name)
            cpath = os.path.join(wdir, MANIFEST_VIDEO_CHAPTERS_FILE)
            cman: Dict[str, str] = self._read_json_file(cpath, {})
            fname = cman.pop(chapter_id, None)
            if fname:
                fpath = os.path.join(wdir, fname)
                if os.path.isfile(fpath):
                    try:
                        os.remove(fpath)
                        cleaned.append(fpath)
                    except OSError:
                        pass
                if cman:
                    self._write_json_file(cpath, cman)
                else:
                    if os.path.isfile(cpath):
                        try:
                            os.remove(cpath)
                        except OSError:
                            pass
                    try:
                        if os.path.isdir(wdir) and not os.listdir(wdir):
                            os.rmdir(wdir)
                            wman.pop(work_id, None)
                            self._write_json_file(wman_path, wman)
                    except OSError:
                        pass
        except Exception as e:
            print(f"[LocalSync] 清理短视频分镜文件失败 {chapter_id}: {e}")
        return cleaned

    def delete_video_work_dir(self, work_id: str) -> List[str]:
        """清理某作品在本地短视频分镜目录中的所有系统生成文件"""
        cleaned: List[str] = []
        try:
            settings = self.get_sync_settings()
            root_dir = (settings.get("sync_dir") or "").strip()
            if not root_dir:
                return cleaned
            video_root = os.path.join(root_dir, VIDEO_SYNC_SUBDIR)
            wman_path = os.path.join(video_root, MANIFEST_VIDEO_WORKS_FILE)
            wman: Dict[str, str] = self._read_json_file(wman_path, {})
            folder_name = wman.pop(work_id, None)
            if folder_name:
                cleaned = self._cleanup_video_work_dir_files(
                    os.path.join(video_root, folder_name)
                )
                self._write_json_file(wman_path, wman)
        except Exception as e:
            print(f"[LocalSync] 清理短视频作品同步目录失败 {work_id}: {e}")
        return cleaned

    def auto_sync_video_script_if_enabled(
        self, chapter_id: str, user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """若开启自动同步，则将分镜脚本自动写入本地；异常不抛出以免影响主流程"""
        try:
            settings = self.get_sync_settings()
            if not (settings["auto_sync"] and settings["sync_dir"]):
                return {"synced": False, "auto_sync": False, "file_path": "", "error": ""}
            res = self.sync_video_script(chapter_id=chapter_id, user_id=user_id)
            return {
                "synced": True,
                "auto_sync": True,
                "file_path": res["file_path"],
                "error": "",
            }
        except Exception as e:
            print(f"[LocalSync] 自动同步短视频分镜 {chapter_id} 失败: {e}")
            return {
                "synced": False,
                "auto_sync": True,
                "file_path": "",
                "error": str(e),
            }

    def auto_sync_delete_video_script_if_enabled(
        self, work_id: str, chapter_id: str
    ) -> List[str]:
        """删除分镜/章节时同步清理本地分镜 md（无论是否开自动，只要本地存在追踪文件就清理以免残留）"""
        return self.delete_video_script_file(work_id, chapter_id)

    def auto_sync_delete_video_work_if_enabled(self, work_id: str) -> List[str]:
        """删除导入作品时同步清理本地正文与分镜目录中本系统生成的文件"""
        cleaned = self.delete_video_work_dir(work_id)
        try:
            settings = self.get_sync_settings()
            root_dir = (settings.get("sync_dir") or "").strip()
            if root_dir:
                works_manifest_path = os.path.join(root_dir, MANIFEST_WORKS_FILE)
                works_manifest: Dict[str, str] = self._read_json_file(works_manifest_path, {})
                folder_name = works_manifest.pop(work_id, None)
                if folder_name:
                    wdir = os.path.join(root_dir, folder_name)
                    self._cleanup_removed_work_dir(wdir)
                    self._write_json_file(works_manifest_path, works_manifest)
                    cleaned.append(wdir)
        except Exception as e:
            print(f"[LocalSync] 清理导入作品目录 {work_id} 失败: {e}")
        return cleaned


local_sync_manager = LocalSyncManager()

