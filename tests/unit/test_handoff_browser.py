import unittest

from mt5_market_engine.handoff.browser import ChatGPTWebSender


class HandoffBrowserTests(unittest.TestCase):
    def test_only_exact_chatgpt_https_hostname_is_trusted(self) -> None:
        self.assertTrue(ChatGPTWebSender._trusted_chatgpt_url("https://chatgpt.com/c/test"))
        self.assertFalse(ChatGPTWebSender._trusted_chatgpt_url("http://chatgpt.com/c/test"))
        self.assertFalse(
            ChatGPTWebSender._trusted_chatgpt_url("https://chatgpt.com.example.invalid/c/test")
        )
        self.assertFalse(ChatGPTWebSender._trusted_chatgpt_url(None))


if __name__ == "__main__":
    unittest.main()
