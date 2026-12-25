import tempfile
import unittest
from pathlib import Path

from bot_bale.commands import CommandRouter
from bot_bale.models import IncomingMessage, MessageKind
from bot_bale.research_inbox import ResearchInbox, register_research_inbox_commands


def incoming(text, user_id="u1", chat_id="c1"):
    return IncomingMessage(
        platform="bale", user_id=user_id, chat_id=chat_id,
        message_id="m1", kind=MessageKind.TEXT, text=text,
    )


class ResearchInboxCommandTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.inbox = ResearchInbox(Path(self.tempdir.name) / "inbox.sqlite3")

        async def fallback(message):
            return "fallback"

        self.router = CommandRouter(fallback)
        register_research_inbox_commands(self.router, self.inbox)

    async def asyncTearDown(self):
        self.inbox.close()
        self.tempdir.cleanup()

    async def test_hypothesis_command_stages_item_without_claiming_engine_submission(self):
        answer = await self.router(incoming(
            "/hypothesis آیا افزایش حجم پیش از شکست مقاومت در تایم‌فریم یک‌ساعته تکرارپذیر است؟"
        ))
        self.assertIn("در انتظار بررسی", answer)
        self.assertIn("هنوز به موتور تحلیل ارسال نشده", answer)
        self.assertEqual(len(self.inbox.recent("bale", "c1", "u1")), 1)

    async def test_inbox_lists_only_the_current_user_items(self):
        await self.router(incoming(
            "/hypothesis آیا افزایش حجم پیش از شکست مقاومت در تایم‌فریم یک‌ساعته تکرارپذیر است؟",
            user_id="u1",
        ))
        own = await self.router(incoming("/research-inbox", user_id="u1"))
        other = await self.router(incoming("/research-inbox", user_id="u2"))
        self.assertIn("افزایش حجم", own)
        self.assertIn("هنوز به موتور ارسال نشده", own)
        self.assertIn("خالی است", other)

    async def test_hypothesis_requires_content_and_enforces_length(self):
        short = await self.router(incoming("/hypothesis کوتاه"))
        long = await self.router(incoming("/hypothesis " + "x" * 4001))
        self.assertIn("۱۲ نویسه", short)
        self.assertIn("۴۰۰۰ نویسه", long)
        self.assertEqual(self.inbox.recent("bale", "c1", "u1"), ())

    async def test_clear_command_deletes_only_current_users_drafts(self):
        await self.router(incoming(
            "/hypothesis آیا افزایش حجم پیش از شکست مقاومت در تایم‌فریم یک‌ساعته تکرارپذیر است؟",
            user_id="u1",
        ))
        await self.router(incoming(
            "/hypothesis آیا رفتار قیمت پس از بازگشایی بازار در داده‌های گذشته تکرار می‌شود؟",
            user_id="u2",
        ))
        answer = await self.router(incoming("/clear-research-inbox", user_id="u1"))
        self.assertIn("1 فرضیه محلی", answer)
        self.assertEqual(self.inbox.recent("bale", "c1", "u1"), ())
        self.assertEqual(len(self.inbox.recent("bale", "c1", "u2")), 1)

    async def test_platform_bot_username_suffix_is_supported(self):
        answer = await self.router(incoming(
            "/hypothesis@research_bot آیا افزایش حجم پیش از شکست مقاومت در تایم‌فریم یک‌ساعته تکرارپذیر است؟"
        ))
        self.assertIn("در انتظار بررسی", answer)


if __name__ == "__main__":
    unittest.main()
