#!/usr/bin/env python3

import unittest


class OpenClawStatusTest(unittest.TestCase):
    def test_parse_recent_tokens_and_model(self) -> None:
        from openclaw_pi_screen.openclaw_status import parse_openclaw_status_json  # type: ignore

        sample = {
            "channelSummary": ["Telegram: configured", "  - default (token:config)"],
            "sessions": {
                "recent": [
                    {
                        "model": "gpt-5.2",
                        "totalTokens": 10039,
                        "remainingTokens": 389961,
                        "percentUsed": 3,
                    }
                ]
            },
        }

        s = parse_openclaw_status_json(sample)
        self.assertEqual(s.model, "gpt-5.2")
        self.assertEqual(s.total_tokens, 10039)
        self.assertEqual(s.remaining_tokens, 389961)
        self.assertEqual(s.percent_used, 3)
        self.assertEqual(s.channel_code, "TG")
        self.assertIn(s.channel_state, {"CFG", "OK", "UNK"})
        self.assertIn("Telegram", s.channel_text)

    def test_format_k(self) -> None:
        from openclaw_pi_screen.openclaw_status import format_tokens_short  # type: ignore

        self.assertEqual(format_tokens_short(999), "999")
        # Uppercase K so it renders on the 5x7 font.
        self.assertEqual(format_tokens_short(1000), "1K")
        self.assertEqual(format_tokens_short(15499), "15K")
        self.assertEqual(format_tokens_short(999999), "999K")


if __name__ == "__main__":
    unittest.main()
