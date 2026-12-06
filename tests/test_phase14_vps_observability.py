"""Testes automatizados do Card 14.4: Observabilidade da VPS & Chat ao Vivo no /status do Telegram."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bot_99freelas.crawler.controller import MonitorController
from bot_99freelas.notifier.telegram import TelegramNotifier


class TestCard144VPSObservability(unittest.TestCase):
    def test_controller_records_chat_sync_and_exposes_system_resources(self):
        ctrl = MonitorController()
        self.assertEqual(ctrl.get_status()["last_chat_sync"], "Aguardando")

        ctrl.record_chat_sync_event()
        st = ctrl.get_status()
        self.assertNotEqual(st["last_chat_sync"], "Aguardando")
        self.assertIn("system_resources", st)
        self.assertIn("cloud_sync", st)
        self.assertIsNotNone(st["system_resources"]["disk_total_gb"])

    def test_telegram_status_includes_vps_chat_live_and_cloud_sync_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            tg = TelegramNotifier(config_path=Path(tmp) / "tg.json")
            tg.save_config({"enabled": True, "bot_token": "123:ABC", "chat_id": "901857"})

            fake_status = {
                "running": True,
                "cycles_completed": 5,
                "proposal_dry_run": False,
                "session_valid": True,
                "connections_used": 2,
                "max_connections": 20,
                "last_scan": "05/12 23:30:00",
                "interval_seconds": 600,
                "chat_interval_seconds": 25,
                "last_chat_sync": "23:31:15",
                "last_scan_summary": {"urls_scanned": 7, "total_found": 55, "new_found": 2},
                "search_config": {
                    "categories": ["web-mobile-e-software"],
                    "search_queries": ["python", "api"],
                    "sort_order": "mais-recentes",
                    "max_proposals": 15,
                    "min_budget": 100.0,
                },
                "system_resources": {
                    "ram_used_mb": 650,
                    "ram_total_mb": 3584,
                    "ram_percent": 18.1,
                    "disk_used_gb": 4.2,
                    "disk_total_gb": 30.0,
                    "disk_percent": 14.0,
                    "db_size_kb": 980.0,
                },
                "cloud_sync": {
                    "enabled": True,
                    "last_push_at": "2026-12-05T23:30:12",
                    "last_error": "",
                },
            }

            with patch("bot_99freelas.crawler.controller.monitor_controller.get_status", return_value=fake_status):
                text, kb = tg._build_status_response()

            self.assertIn("a cada 10min", text)
            self.assertIn("Chat ao Vivo", text)
            self.assertIn("a cada 25s", text)
            self.assertIn("23:31:15", text)
            self.assertIn("RAM 650/3584 MB (18.1%)", text)
            self.assertIn("Disco 4.2/30.0 GB (14.0%)", text)
            self.assertIn("DB 980 KB", text)
            self.assertIn("sync: 23:30", text)
            self.assertIn("inline_keyboard", kb)


if __name__ == "__main__":
    unittest.main()
