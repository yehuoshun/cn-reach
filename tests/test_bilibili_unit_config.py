"""B站 cookie 路径发现 / 冻结根目录 / 适配器注册表单元测试 —— 全部离线，零第三方依赖。

从 test_bilibili_unit.py 拆分重构时漏搬回这 13 条，这里补回；
运行：
    python -m unittest discover -s tests -t .
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from adapters.bilibili import client as C


class CookiePathTest(unittest.TestCase):
    """cookie 文件查找顺序：环境变量 → 工作区 config → 仓库 config → 旧 OpenClaw 布局。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ws = self.root / "ws"
        self.repo = self.root / "ws" / "code" / "cn-reach"
        self.ws.mkdir(parents=True)
        self.repo.mkdir(parents=True)

        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        for key in ("CNREACH_BILI_COOKIE", "BILI_COOKIE_FILE"):
            os.environ.pop(key, None)

        for name, value in (("workspace_root", lambda: self.ws), ("REPO_ROOT", self.repo)):
            p = mock.patch.object(C, name, value)
            p.start()
            self.addCleanup(p.stop)

    def _touch(self, path, text="SESSDATA=x; bili_jct=y"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_env_var_wins_over_files(self):
        self._touch(self.ws / "config" / "bilibili.txt")
        os.environ["CNREACH_BILI_COOKIE"] = str(self.root / "elsewhere.txt")
        self.assertEqual(C.cookie_path(), self.root / "elsewhere.txt")

    def test_second_env_var_alone_also_works(self):
        os.environ["BILI_COOKIE_FILE"] = str(self.root / "legacy.txt")
        self.assertEqual(C.cookie_path(), self.root / "legacy.txt")

    def test_workspace_config_beats_repo_config(self):
        # 仓库里放的是优先级更高的文件名，工作区放的是低优先级的 bilibili.txt：
        # 仍然取工作区 —— 目录优先于文件名顺序。
        self._touch(self.repo / "config" / "bilibili_cookies.txt")
        ws_cookie = self._touch(self.ws / "config" / "bilibili.txt")
        self.assertEqual(C.cookie_path(), ws_cookie)

    def test_workspace_name_order(self):
        second = self._touch(self.ws / "config" / "bilibili.txt")
        self._touch(self.ws / "config" / "bilibili_cookies.txt")
        self.assertEqual(C.cookie_path().name, "bilibili_cookies.txt")
        (self.ws / "config" / "bilibili_cookies.txt").unlink()
        self.assertEqual(C.cookie_path(), second)

    def test_repo_config_used_when_workspace_empty(self):
        repo_cookie = self._touch(self.repo / "config" / "bilibili_cookies.txt")
        self.assertEqual(C.cookie_path(), repo_cookie)

    def test_falls_back_to_workspace_convention(self):
        self.assertEqual(C.cookie_path(), self.ws / "config" / "bilibili_cookies.txt")

    def test_candidates_end_with_legacy_path(self):
        self.assertEqual(C.cookie_candidates()[-1], C.LEGACY_COOKIE)

    def test_load_cookie_reads_the_discovered_file(self):
        self._touch(self.ws / "config" / "bilibili.txt", "SESSDATA=abc\n")
        self.assertEqual(C.load_cookie(), "SESSDATA=abc")

    def test_load_cookie_empty_when_missing(self):
        self.assertEqual(C.load_cookie(), "")


class FrozenRootTest(unittest.TestCase):
    """PyInstaller 冻结后 __file__ 在 _MEIxxxx 临时目录，要找 exe 所在目录。"""

    def test_frozen_uses_executable_dir(self):
        exe = Path(tempfile.gettempdir()) / "cn-reach-fake" / "cn-reach.exe"
        with mock.patch.object(C.sys, "frozen", True, create=True), \
                mock.patch.object(C.sys, "executable", str(exe)):
            self.assertEqual(C._app_root(), exe.parent.resolve())

    def test_dev_uses_repo_root(self):
        self.assertEqual(C._app_root(), Path(C.__file__).resolve().parents[2])


class RegistryTest(unittest.TestCase):
    def test_get_adapter(self):
        from adapters import get_adapter, list_adapters
        self.assertIn("bilibili", list_adapters())
        self.assertEqual(get_adapter("bilibili").name, "bilibili")

    def test_unknown_platform(self):
        from adapters import get_adapter
        with self.assertRaises(KeyError):
            get_adapter("nope")
