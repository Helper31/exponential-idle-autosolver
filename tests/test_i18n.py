import os
import tempfile
import unittest

from i18n import (
    MESSAGES, get_language, load_saved_language, other_language, save_language, set_language, t,
)
from solver import format_eta


class TestI18n(unittest.TestCase):
    def setUp(self):
        self._old = get_language()

    def tearDown(self):
        set_language(self._old)

    def test_all_messages_have_both_languages(self):
        self.assertGreater(len(MESSAGES), 100)
        for key, (ru, en) in MESSAGES.items():
            self.assertTrue(ru.strip(), key)
            self.assertTrue(en.strip(), key)
            # В английских строках не должно оставаться русских букв.
            self.assertFalse(any("а" <= ch.lower() <= "я" or ch in "ёЁ" for ch in en), key)

    def test_language_switch(self):
        set_language("ru")
        self.assertEqual(get_language(), "ru")
        self.assertEqual(other_language(), "en")
        self.assertEqual(t("btn.check"), "Проверить")
        self.assertEqual(t("btn.language"), "EN")
        set_language("en")
        self.assertEqual(get_language(), "en")
        self.assertEqual(other_language(), "ru")
        self.assertEqual(t("btn.check"), "Check")
        self.assertEqual(t("btn.language"), "RU")

    def test_format_placeholders(self):
        set_language("en")
        text = t("preflight.resolution", width=720, height=1600)
        self.assertIn("720", text)
        self.assertIn("1600", text)
        self.assertIn("SCYBER1", t("diag.connected_message", serial="SCYBER1"))
        set_language("ru")
        self.assertIn("720", t("preflight.resolution", width=720, height=1600))

    def test_eta_language(self):
        set_language("ru")
        self.assertEqual(format_eta(65), "~1м 05с")
        set_language("en")
        self.assertEqual(format_eta(65), "~1m 05s")
        self.assertEqual(format_eta(3725), "~1h 02m 05s")

    def test_unknown_language_rejected(self):
        with self.assertRaises(ValueError):
            set_language("de")

    def test_saved_language_round_trip(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "settings.json")
            with patch("i18n.settings_path", return_value=path):
                set_language("ru")
                self.assertTrue(save_language("en"))
                set_language("ru")
                self.assertEqual(load_saved_language(), "en")
                # Повреждённый файл не должен ломать запуск.
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write("not json")
                set_language("ru")
                self.assertEqual(load_saved_language(), "ru")

    def test_solver_log_templates(self):
        set_language("en")
        line = t(
            "solver.round_log", round=1, mode="Expert", elapsed=1.93, taps=58,
            tps=30.0, earned=25, target=100, speed=9.5, eta="~0m 05s",
        )
        self.assertIn("Round 1 [Expert]", line)
        self.assertIn("Farmed: 25/100 ★", line)
        set_language("ru")
        line = t(
            "solver.round_log", round=1, mode="Expert", elapsed=1.93, taps=58,
            tps=30.0, earned=25, target=100, speed=9.5, eta="~0м 05с",
        )
        self.assertIn("Раунд 1 [Expert]", line)
        self.assertIn("Накоплено: 25/100 ★", line)

    def test_friendly_error_language(self):
        from gui import friendly_error

        set_language("en")
        title, message = friendly_error(RuntimeError("Monkey server failed"))
        self.assertEqual(title, "Could not start fast input")
        self.assertIn("Monkey input server failed to start", message)
        set_language("ru")
        title, message = friendly_error(RuntimeError("Monkey server failed"))
        self.assertEqual(title, "Не удалось запустить быстрый ввод")
        self.assertIn("Сервер ввода Monkey не запустился", message)


if __name__ == "__main__":
    unittest.main()
