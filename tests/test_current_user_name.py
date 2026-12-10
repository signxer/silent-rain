"""test_current_user_name —— 校验「读取当前登录用户自己姓名」的能力。

覆盖 current_user_name 的两条读取路径：
  1. 页面右上角用户盒子 .ccb-user-box 有名字；
  2. 盒子读不到时退到 localStorage['userName']；
  3. 两条都读不到时返回空字符串（由调用方降级提示）。
只使用假页面，不触碰真实站点，不产生网络请求。
"""
import unittest

from main import AutoLearner


class _BoxLocator:
    """模拟 .ccb-user-box 的选择器结果；text 为可读取的名字，None 表示 DOM 里没有。"""
    def __init__(self, text):
        self._text = text

    async def inner_text(self, timeout=0):
        if self._text is None:
            raise Exception("element not found")
        return self._text


class _FakePage:
    """只实现 current_user_name 用到的接口。"""
    def __init__(self, box_text, ls_user_name):
        self._box_text = box_text
        self._ls_user_name = ls_user_name

    def locator(self, selector):
        # 只有用户盒子这条路径会被调用；其他选择器按不存在处理
        if selector == ".ccb-user-box":
            return _BoxLocator(self._box_text)
        return _BoxLocator(None)

    async def evaluate(self, expression):
        assert "localStorage.getItem('userName')" in expression
        return self._ls_user_name


class CurrentUserNameTest(unittest.TestCase):
    def setUp(self):
        self.learner = AutoLearner()

    def test_reads_name_from_user_box(self):
        page = _FakePage(box_text="  曹书恒  ", ls_user_name="fallback")
        self.assertEqual(
            asyncio_run(self.learner.current_user_name(page)),
            "曹书恒",
        )

    def test_falls_back_to_local_storage(self):
        # 盒子里读不到 -> 取 localStorage
        page = _FakePage(box_text=None, ls_user_name="李四")
        self.assertEqual(
            asyncio_run(self.learner.current_user_name(page)),
            "李四",
        )

    def test_empty_when_nothing_found(self):
        page = _FakePage(box_text=None, ls_user_name="")
        self.assertEqual(
            asyncio_run(self.learner.current_user_name(page)),
            "",
        )


def asyncio_run(coro):
    import asyncio
    return asyncio.run(coro)


if __name__ == "__main__":
    unittest.main()