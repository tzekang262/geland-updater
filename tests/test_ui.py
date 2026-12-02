import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_system import Fixture


@unittest.skipUnless(os.name == 'nt', 'Native Windows layout test')
class UITests(Fixture):
    def setUp(self):
        super().setUp()
        self.environment = patch.dict(os.environ, {'GELAND_CLIENT_HOME': str(Path(self.tmp.name) / 'client')})
        self.environment.start(); self.addCleanup(self.environment.stop)
        from geland.desktop import App
        from geland.client import Client
        # A configured production endpoint must never turn layout tests into
        # background network jobs or access the live database.
        with patch('geland.desktop.Client',side_effect=lambda config: Client({})):
            self.app = App()
        self.app.enable_file_drop = lambda: None
        self.addCleanup(self.app.destroy)
        self.app.cat = self.cat
        self.app.render_releases()

    def test_three_player_menu_entries_and_component_defaults(self):
        self.assertEqual([self.app.tabs.tab(t, 'text') for t in self.app.tabs.tabs()], ['漢化管理', '其他工具', '設定'])
        self.assertTrue(all(v.get() for v in self.app.component_vars.values()))

    def test_unmade_map_is_unselected_and_has_no_target(self):
        self.app.cat["components"]["map"].update(publish_enabled=False, unavailable_reason="本版尚未製作")
        self.app.render_components()
        self.assertFalse(self.app.component_vars["map"].get())
        self.assertEqual(self.app.version_ids["map"], {})
        self.assertEqual(self.app.override_vars["map"].get(), "")
        self.assertTrue(self.app.component_vars["text"].get())

    def test_player_components_fit_minimum_and_default_sizes(self):
        for width, height in ((790, 600), (1060, 730), (1280, 900)):
            self.app.geometry(f'{width}x{height}'); self.app.update()
            frame = self.app.component_frame
            for cid, box in self.app.component_boxes.items():
                self.assertLessEqual(box.winfo_x() + box.winfo_width(), frame.winfo_width() + 1)
            self.assertGreater(self.app.details.winfo_height(), 70)

    def test_author_and_admin_views_require_authorization(self):
        self.app.logged_in({'uid': 'none', 'admin': False, 'grant': {}})
        self.assertEqual(len(self.app.tabs.tabs()), 3)
        self.app.logged_in({'uid': 'admin', 'admin': True, 'grant': {}})
        self.assertEqual(len(self.app.tabs.tabs()), 4)
        self.app.tabs.select(self.app.author_tab)
        self.app.update()
        self.app.read_admin_settings()
        self.assertIn('[]', self.app.admin_text.get('1.0', 'end'))
