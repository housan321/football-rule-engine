from __future__ import annotations

import os
import smtplib
import unittest
from datetime import datetime
from unittest.mock import patch

from rule_engine.engine import AnalysisResult
from rule_engine.models import Match
from rule_engine.notify import (
    EmailConfig,
    email_config_from_env,
    format_actionable_body,
    send_actionable_email,
)


def make_result(actionable: bool = True) -> AnalysisResult:
    match = Match(
        fixture_id=123,
        match_time=datetime(2026, 11, 8, 12, 0),
        league="测试联赛",
        home="主队",
        away="客队",
    )
    return AnalysisResult(
        match=match,
        strategy="water_t60",
        strategy_label="water T-60m",
        analysis_time=datetime(2026, 11, 8, 11, 0),
        prev_time=datetime(2026, 11, 8, 10, 0),
        direction="home",
        triggered=actionable,
        confidence=100 if actionable else 0,
        confidence_label="触发" if actionable else "未触发",
        stake="1单位" if actionable else "仅观察",
        summary="",
        reason="测试",
        line=-0.5,
        water=0.90 if actionable else None,
        side_line=-0.5 if actionable else None,
        is_giving=True,
        experimental_default=actionable,
        actionable=actionable,
    )


class NotifyTests(unittest.TestCase):
    def test_body_only_actionable(self):
        body = format_actionable_body([make_result(True), make_result(False)])
        self.assertIn("可下注场次：1", body)
        self.assertIn("123", body)
        self.assertIn("-0.50", body)
        self.assertIn("T-60", body)

    def test_body_marks_position_tiers_and_excludes_t10(self):
        s1 = make_result(True)
        s1.strategy = "water_t60"
        s1.side_line = 0.75
        s1.is_giving = False
        s2 = make_result(True)
        s2.strategy = "conflict_t10"
        s2.strategy_label = "conflict T-10m"
        s2.side_line = 0.5
        s2.is_giving = False
        s2.match.league = "英超"
        s2.match.fixture_id = 999
        body = format_actionable_body([s1, s2])
        self.assertIn("可下注场次：1", body)
        self.assertIn("S1-core (0.75-1.0%)", body)
        self.assertIn("仓位标记：S1-core 1", body)
        self.assertNotIn("S2 (0.25%)", body)
        self.assertNotIn("999", body)

    def test_t10_only_is_not_emailed(self):
        s2 = make_result(True)
        s2.strategy = "conflict_t10"
        s2.strategy_label = "conflict T-10m"
        s2.side_line = 0.5
        s2.is_giving = False
        s2.match.league = "英超"
        body = format_actionable_body([s2])
        self.assertIn("可下注场次：0", body)
        self.assertNotIn("S2 (0.25%)", body)

    def test_water_t90_is_emailed(self):
        result = make_result(True)
        result.strategy = "water_t90"
        result.strategy_label = "water T-90m"
        result.side_line = 0.75
        result.is_giving = False
        result.match.fixture_id = 777
        body = format_actionable_body([result])
        self.assertIn("可下注场次：1", body)
        self.assertIn("777", body)
        self.assertIn("water T-90m", body)
        self.assertIn("S1-core (0.75-1.0%)", body)

    def test_subject_includes_position_counts(self):
        cfg = EmailConfig(
            host="127.0.0.1", port=25, mail_from="a@example.com",
            mail_to=["b@example.com"], use_tls=False,
        )
        sent_messages = []

        class FakeSMTP:
            def __init__(self, *args, **kwargs):
                pass

            def ehlo(self):
                pass

            def send_message(self, message):
                sent_messages.append(message)

            def quit(self):
                pass

        result = make_result(True)
        result.strategy = "water_t60"
        result.side_line = 0.75
        result.is_giving = False
        with patch("rule_engine.notify.smtplib.SMTP", FakeSMTP):
            send_actionable_email([result], cfg)
        self.assertIn("S1-core 1", sent_messages[0]["Subject"])

    def test_config_from_env(self):
        env = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "587",
            "SMTP_USER": "user@example.com",
            "SMTP_PASSWORD": "secret",
            "MAIL_FROM": "user@example.com",
            "MAIL_TO": "a@example.com,b@example.com",
        }
        with patch.dict(os.environ, env, clear=False):
            cfg = email_config_from_env()
        self.assertIsNotNone(cfg)
        self.assertEqual(cfg.host, "smtp.example.com")
        self.assertEqual(cfg.port, 587)
        self.assertEqual(cfg.mail_to, ["a@example.com", "b@example.com"])
        self.assertTrue(cfg.use_tls)

    def test_missing_config(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(email_config_from_env())

    def test_empty_ssl_tls_secrets_use_defaults(self):
        env = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "587",
            "SMTP_USER": "user@example.com",
            "SMTP_PASSWORD": "secret",
            "SMTP_SSL": "",
            "SMTP_TLS": "",
            "MAIL_FROM": "user@example.com",
            "MAIL_TO": "a@example.com",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = email_config_from_env()
        self.assertIsNotNone(cfg)
        self.assertFalse(cfg.use_ssl)
        self.assertTrue(cfg.use_tls)

    def test_port_465_defaults_to_ssl(self):
        env = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "465",
            "SMTP_USER": "user@example.com",
            "SMTP_PASSWORD": "secret",
            "MAIL_TO": "a@example.com",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = email_config_from_env()
        self.assertIsNotNone(cfg)
        self.assertEqual(cfg.port, 465)
        self.assertTrue(cfg.use_ssl)
        self.assertFalse(cfg.use_tls)

    def test_ssl_without_port_defaults_to_465(self):
        env = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_SSL": "true",
            "SMTP_USER": "user@example.com",
            "SMTP_PASSWORD": "secret",
            "MAIL_TO": "a@example.com",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = email_config_from_env()
        self.assertIsNotNone(cfg)
        self.assertEqual(cfg.port, 465)
        self.assertTrue(cfg.use_ssl)

    def test_explicit_ssl_false_is_respected(self):
        env = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "465",
            "SMTP_SSL": "false",
            "MAIL_FROM": "a@example.com",
            "MAIL_TO": "a@example.com",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = email_config_from_env()
        self.assertIsNotNone(cfg)
        self.assertFalse(cfg.use_ssl)

    def test_no_actionable_sends_nothing(self):
        cfg = EmailConfig(
            host="127.0.0.1", port=25, mail_from="a@example.com",
            mail_to=["b@example.com"],
        )
        self.assertEqual(send_actionable_email([make_result(False)], cfg), 0)

    def test_send_attaches_only_the_provided_rows(self):
        cfg = EmailConfig(
            host="127.0.0.1", port=25, mail_from="a@example.com",
            mail_to=["b@example.com"], use_tls=False,
        )
        sent_messages = []

        class FakeSMTP:
            def __init__(self, *args, **kwargs):
                pass

            def ehlo(self):
                pass

            def login(self, user, password):
                pass

            def send_message(self, message):
                sent_messages.append(message)

            def quit(self):
                pass

        with patch("rule_engine.notify.smtplib.SMTP", FakeSMTP):
            sent = send_actionable_email(
                [make_result(True), make_result(False)],
                cfg,
                attachment=("per_run.csv", b"only-new-rows"),
            )

        self.assertEqual(sent, 1)
        message = sent_messages[0]
        attachments = list(message.iter_attachments())
        self.assertEqual(len(attachments), 1)
        self.assertEqual(attachments[0].get_filename(), "per_run.csv")
        self.assertEqual(attachments[0].get_content_type(), "text/csv")
        self.assertEqual(attachments[0].get_payload(decode=True), b"only-new-rows")

    def test_send_failure_reports_stage_not_quit_error(self):
        cfg = EmailConfig(
            host="127.0.0.1", port=587, mail_from="a@example.com",
            mail_to=["b@example.com"], use_tls=True,
        )

        class BrokenSMTP:
            def __init__(self, *args, **kwargs):
                pass

            def ehlo(self):
                raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")

            def quit(self):
                raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")

        with patch("rule_engine.notify.smtplib.SMTP", BrokenSMTP):
            with self.assertRaises(RuntimeError) as ctx:
                send_actionable_email([make_result(True)], cfg)

        message = str(ctx.exception)
        self.assertIn("SMTP ehlo failed", message)
        self.assertIn("127.0.0.1:587", message)

    def test_port_465_without_ssl_reports_hint(self):
        cfg = EmailConfig(
            host="127.0.0.1", port=465, mail_from="a@example.com",
            mail_to=["b@example.com"], use_tls=True,
        )

        class BrokenSMTP:
            def __init__(self, *args, **kwargs):
                raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")

        with patch("rule_engine.notify.smtplib.SMTP", BrokenSMTP):
            with self.assertRaises(RuntimeError) as ctx:
                send_actionable_email([make_result(True)], cfg)

        self.assertIn("SMTP_SSL=true", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
