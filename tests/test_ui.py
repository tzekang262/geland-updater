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

    def test_three_player_menu_entries_and_empty_pending_list(self):
        self.assertEqual([self.app.tabs.tab(t, 'text') for t in self.app.tabs.tabs()], ['漢化管理', '其他工具', '設定'])
        self.assertEqual(self.app.install_choices,{})
        self.assertEqual(self.app.component_vars,{})
        self.assertTrue(self.app.install_button.instate(["disabled"]))

    def test_unmade_map_is_unselected_and_has_no_target(self):
        self.app.cat["components"]["map"].update(publish_enabled=False, unavailable_reason="本版尚未製作")
        self.app.render_releases()
        self.assertNotIn('map',self.app.component_vars)
        with self.assertRaises(Exception):self.app.pick_install_file('map','m1',True)
        self.app.pick_install_file('text','t2',True)
        self.assertIn('text',self.app.component_vars)
        self.assertNotIn('map',self.app.component_vars)

    def test_text_only_import_preview_does_not_require_map_file(self):
        self.app.cat['releases']=[{'id':'text-base','components':{'text':'t1'},'author':'A','author_id':'A','withdrawn':False}]
        self.app.cat['versions']=[v for v in self.app.cat['versions'] if v['component']=='text']
        self.app.logged_in({'uid':'owner','admin':True,'grant':{}})
        path=Path(self.tmp.name)/'dictionary.ipf';path.write_bytes(self.payloads['t2'])
        with patch.object(self.app,'job',side_effect=lambda label,work,done:done(work())):
            self.app.import_path(str(path))
        self.assertEqual(set(self.app.publish_component_vars),{'dictionary.ipf'})
        self.app.preview_publish()
        self.assertEqual(set(self.app.publish_ready[1]),{'text'})
        self.assertNotIn('沿用：世界地圖',self.app.preview.get('1.0','end'))

    def test_text_only_import_preview_can_inherit_map_without_uploading_it(self):
        self.app.logged_in({'uid':'owner','admin':True,'grant':{}})
        path=Path(self.tmp.name)/'dictionary.ipf';path.write_bytes(self.payloads['t2'])
        with patch.object(self.app,'job',side_effect=lambda label,work,done:done(work())):
            self.app.import_path(str(path))
        self.app.preview_publish()
        self.assertEqual(set(self.app.publish_ready[1]),{'text'})
        self.assertIn('沿用：世界地圖',self.app.preview.get('1.0','end'))

    def test_map_only_install_reports_preserved_unidentified_text(self):
        from geland.core import Installer
        self.install('r1',['text'])
        external=b'external text from another author'
        self.installer.target('text').write_bytes(external)
        self.app.path_var.set(str(self.root));self.app.pick_install_file('map','m1',True)
        with patch.object(self.app.client,'catalog',return_value=self.cat),patch.object(self.app.client,'fetch',side_effect=self.fetch),patch('geland.desktop.Installer',side_effect=lambda root,cat,**kwargs:Installer(root,cat,running=lambda:False,**kwargs)),patch('geland.desktop.game_running',return_value=False),patch.object(self.app,'job',side_effect=lambda label,work,done:done(work())):
            self.app.install()
        self.assertIn('已保留外部文字漢化',self.app.status.get())
        self.assertIn('版本未識別',self.app.status.get())
        self.assert_file('text',external);self.assert_file('map',self.payloads['m1'])

    def test_player_components_fit_minimum_and_default_sizes(self):
        self.app.pick_install_file('text','t2',True)
        self.app.pick_install_file('map','m1',True)
        for width, height in ((790, 600), (1060, 730), (1280, 900)):
            self.app.geometry(f'{width}x{height}'); self.app.update()
            frame = self.app.component_frame
            for box in self.app.cart_remove_buttons.values():
                self.assertLessEqual(box.winfo_rootx()+box.winfo_width(),frame.winfo_rootx()+frame.winfo_width()+1)
            self.assertFalse(hasattr(self.app,"details"))

    def test_author_and_admin_views_require_authorization(self):
        self.app.logged_in({'uid': 'none', 'admin': False, 'grant': {}})
        self.assertEqual(len(self.app.tabs.tabs()), 3)
        self.app.logged_in({'uid': 'admin', 'admin': True, 'grant': {}})
        self.assertEqual(len(self.app.tabs.tabs()), 4)
        self.app.tabs.select(self.app.author_tab)
        self.app.update()
        self.app.read_admin_settings()
        self.assertIn('[]', self.app.admin_text.get('1.0', 'end'))

    def test_auth_controls_follow_session_and_enabled_providers(self):
        self.app.auth_checked = True
        self.app.auth_providers = {"discord"}
        self.app.update_auth_controls()
        self.assertFalse(self.app.login_buttons["discord"].instate(["disabled"]))
        self.assertTrue(self.app.login_buttons["google"].instate(["disabled"]))
        self.assertTrue(self.app.logout_button.instate(["disabled"]))
        self.assertTrue(self.app.cancel_login_button.instate(["disabled"]))
        self.assertTrue(all(b.instate(["disabled"]) for b in self.app.link_buttons.values()))
        self.app.logged_in({"uid":"owner", "admin":True, "grant":{}})
        self.assertIn("最高管理者", self.app.auth_status.cget("text"))
        self.assertTrue(self.app.login_buttons["discord"].instate(["disabled"]))
        self.assertFalse(self.app.logout_button.instate(["disabled"]))
        self.assertFalse(self.app.link_buttons["discord"].instate(["disabled"]))
        self.assertTrue(self.app.link_buttons["google"].instate(["disabled"]))

    def test_cancellation_only_enabled_during_auth_and_preserves_current_user(self):
        user = {"uid":"owner", "admin":False, "grant":{}}
        self.app.user = user
        self.app.auth_pending = True
        self.app.auth_linking = True
        self.app.update_auth_controls()
        self.assertFalse(self.app.cancel_login_button.instate(["disabled"]))
        self.assertTrue(self.app.logout_button.instate(["disabled"]))
        self.app.cancel_login()
        self.assertTrue(self.app.login_cancel.is_set())
        self.assertIs(self.app.user, user)
        self.assertTrue(self.app.cancel_login_button.instate(["disabled"]))
        self.assertIn("正在取消", self.app.auth_status.cget("text"))

    def test_login_and_linking_cannot_replace_an_active_account(self):
        from geland.core import SafetyError
        self.app.auth_providers = {"discord"}
        with self.assertRaises(SafetyError):
            self.app.login("discord", True)
        self.app.user = {"uid":"owner", "admin":False, "grant":{}}
        with self.assertRaises(SafetyError):
            self.app.login("discord")
        self.assertFalse(self.app.auth_pending)

    def test_already_linked_provider_is_labelled_and_disabled(self):
        self.app.auth_checked = True
        self.app.auth_providers = {"discord", "google"}
        self.app.logged_in({"uid":"owner", "admin":True, "grant":{}, "providers":["discord"]})
        self.assertTrue(self.app.link_buttons["discord"].instate(["disabled"]))
        self.assertEqual(self.app.link_buttons["discord"].cget("text"), "Discord 已綁定")
        self.assertFalse(self.app.link_buttons["google"].instate(["disabled"]))
        from geland.core import SafetyError
        with self.assertRaises(SafetyError):
            self.app.login("discord", True)

    def test_header_update_notice_only_for_a_newer_manager(self):
        self.app.cat["manager_update"] = {"version":"99.0.0"}
        self.app.render_update_notice()
        self.assertEqual(self.app.update_notice.winfo_manager(), "pack")
        self.assertIn("99.0.0", self.app.update_notice.cget("text"))
        for version in ("0.0.1", "invalid"):
            self.app.cat["manager_update"]["version"] = version
            self.app.render_update_notice()
            self.assertEqual(self.app.update_notice.winfo_manager(), "")

    def test_update_badge_has_circle_artwork_and_is_hidden_for_current_version(self):
        from geland import __version__
        self.app.cat['manager_update']={'version':'99.0.0'}
        self.app.render_update_notice();self.app.update_idletasks()
        self.assertTrue(self.app.update_notice.cget('image'))
        self.assertGreaterEqual(self.app.update_notice.winfo_reqheight(),36)
        self.app.cat['manager_update']['version']=__version__
        self.app.render_update_notice()
        self.assertEqual(self.app.update_notice.winfo_manager(),'')

    def test_update_badge_remains_visible_but_cannot_interrupt_busy_or_login(self):
        self.app.cat['manager_update']={'version':'99.0.0'}
        self.app.busy=True;self.app.update_auth_controls()
        self.assertEqual(self.app.update_notice.winfo_manager(),'pack')
        self.assertTrue(self.app.update_notice.instate(['disabled']))
        self.app.busy=False;self.app.auth_pending=True;self.app.update_auth_controls()
        self.assertTrue(self.app.update_notice.instate(['disabled']))
        self.app.auth_pending=False;self.app.update_auth_controls()
        self.assertFalse(self.app.update_notice.instate(['disabled']))

    def test_files_notes_and_checkbox_have_larger_click_targets(self):
        self.app.geometry('1060x820');self.app.update()
        card=self.app.release_cards.cards[0];button=card.files_toggle
        self.assertGreaterEqual(button.winfo_reqheight(),34)
        self.assertLessEqual(button.winfo_reqheight(),54)
        self.assertGreaterEqual(button.winfo_reqwidth(),140)
        self.assertFalse(card.file_body.winfo_manager())
        button.event_generate('<ButtonPress-1>',x=5,y=button.winfo_height()//2)
        button.event_generate('<ButtonRelease-1>',x=5,y=button.winfo_height()//2)
        self.app.update()
        self.assertEqual(card.file_body.winfo_manager(),'pack')
        self.assertEqual(card.note.winfo_manager(),'pack')
        checkbox=card.file_widgets[0]
        self.assertGreaterEqual(checkbox.winfo_reqheight(),40)
        button.invoke();self.assertFalse(card.file_body.winfo_manager())

    def test_short_windows_keep_status_visible_and_settings_scrollable(self):
        page, canvas, content = next(p for p in self.app.scroll_pages if p[2] is self.app.settings)
        self.app.tabs.select(page)
        for height in (540, 600, 760):
            self.app.geometry(f"790x{height}")
            self.app.status.set("目前已是最新版本。" * 12)
            self.app.update()
            footer = self.app.status_label
            self.assertGreater(footer.winfo_height(), 10)
            self.assertLessEqual(footer.winfo_y()+footer.winfo_height(),self.app.winfo_height())
            self.assertGreater(canvas.winfo_height(), 100)
            if content.winfo_reqheight() > canvas.winfo_height():
                canvas.yview_moveto(1); self.app.update()
                last = content.winfo_children()[-1]
                self.assertLessEqual(last.winfo_rooty()+last.winfo_height(),canvas.winfo_rooty()+canvas.winfo_height()+1)

    def test_daily_release_hides_advanced_controls_and_other_management(self):
        self.app.logged_in({"uid":"admin","admin":True,"grant":{}})
        self.assertEqual(len(self.app.author_inner.tabs()),1)
        self.assertFalse(self.app.pub_advanced.winfo_manager())
        self.app.toggle_author_management()
        self.assertGreater(len(self.app.author_inner.tabs()),1)
        self.app.toggle_author_management()
        self.assertEqual(len(self.app.author_inner.tabs()),1)
        self.app.toggle_publish_advanced()
        self.assertEqual(self.app.pub_advanced.winfo_manager(),'pack')

    def test_remembered_session_is_checked_on_refresh_and_expired_session_is_removed(self):
        from geland.client import APIError
        self.app.client.token='expired-test-session'
        def request(path,*args):
            if path=='/me':raise APIError('expired',401)
            if path=='/health':return {'providers':['discord','google']}
            raise AssertionError(path)
        with patch.object(self.app.client,'request',side_effect=request),patch.object(self.app.client,'catalog',return_value=self.cat),patch.object(self.app,'job',side_effect=lambda label,work,done:done(work())):
            self.app.refresh()
        self.assertEqual(self.app.client.token,'')
        self.assertIsNone(self.app.user)

    def test_revoked_authorization_removes_existing_management_pages(self):
        self.app.logged_in({'uid':'owner','admin':True,'grant':{}})
        self.assertTrue(hasattr(self.app,'author_tab'))
        self.app.logged_in({'uid':'owner','admin':False,'grant':{}})
        self.assertFalse(hasattr(self.app,'author_tab'))
        self.assertEqual(len(self.app.tabs.tabs()),3)

    def test_publishing_form_scrolls_in_a_short_window(self):
        self.app.logged_in({'uid':'owner','admin':True,'grant':{}})
        self.app.tabs.select(self.app.author_tab)
        self.app.geometry('790x540');self.app.update()
        tab=self.app.author_inner.select()
        _,canvas,content=next(p for p in self.app.scroll_pages if str(p[0])==tab)
        canvas.yview_moveto(1);self.app.update()
        last=content.winfo_children()[-1]
        self.assertLessEqual(last.winfo_rooty()+last.winfo_height(),canvas.winfo_rooty()+canvas.winfo_height()+1)

    def test_failed_update_helper_keeps_the_existing_window_open(self):
        from unittest.mock import Mock
        from geland.core import atomic_json
        folder=Path(self.tmp.name)/'update-plan';folder.mkdir();plan=folder/'plan.json';atomic_json(plan,{'nonce':'test-nonce'})
        helper=Mock();helper.poll.return_value=1
        callbacks=[]
        def after(delay,callback):callbacks.append(callback)
        def job(label,work,done):done(plan)
        with patch('geland.desktop.sys.frozen',True,create=True),patch('geland.updater.launch_helper',return_value=helper),patch.object(self.app,'job',side_effect=job),patch.object(self.app,'after',side_effect=after),patch.object(self.app,'destroy') as destroy:
            self.app.manager_update()
            self.assertTrue(self.app.busy)
            callbacks.pop(0)()
            destroy.assert_not_called()
            self.assertFalse(self.app.busy)
            self.assertIn('已保留目前程式',self.app.status.get())

    def test_history_edits_selected_own_release_in_place(self):
        self.app.cat['releases'][0]['author_id']='other'
        self.app.logged_in({'uid':'A','admin':True,'grant':{},'nickname':'作者暱稱'})
        self.assertNotIn('r1',self.app.history_records)
        self.app.history_var.set('r2');self.app.select_history_release()
        self.assertEqual(self.app.history_notes.get('1.0','end-1c'),'r2')
        self.app.pub_notes.insert('1.0','unrelated publishing draft')
        self.app.history_notes.delete('1.0','end');self.app.history_notes.insert('1.0','edited right here')
        with patch.object(self.app.client,'request',return_value={}) as request,patch.object(self.app,'refresh'),patch.object(self.app,'job',side_effect=lambda label,work,done:done(work())):
            self.app.act_release('notes')
        request.assert_called_once_with('/release',{'id':'r2','action':'notes','notes':'edited right here'})
        self.app.history_var.set('rb');self.app.select_history_release()
        self.assertEqual(self.app.history_notes.get('1.0','end-1c'),'rb')

    def test_latest_release_ignores_legacy_recommendation(self):
        self.app.cat['recommended']='r1'
        self.app.cat['releases'][1]['published_at']=100
        self.app.release_var.set('');self.app.render_releases()
        self.assertEqual(self.app.release_var.get(),'r2')

    def test_history_revoked_author_does_not_touch_destroyed_widgets(self):
        self.app.logged_in({'uid':'A','admin':True,'grant':{}})
        self.app.logged_in({'uid':'A','admin':False,'grant':{}})
        self.app.render_release_admin()
        self.assertEqual(len(self.app.tabs.tabs()),3)

    def test_many_history_versions_keep_note_editor_near_the_list(self):
        import copy
        template=self.app.cat['releases'][0]
        self.app.cat['releases']=[{**copy.deepcopy(template),'id':f'v{i}','published_at':i,'author_id':'A'} for i in range(50)]
        self.app.cat['recommended']=None
        self.app.logged_in({'uid':'A','admin':True,'grant':{}})
        self.app.toggle_author_management();self.app.tabs.select(self.app.author_tab)
        self.app.author_inner.select(1);self.app.update()
        self.assertEqual(len(self.app.history_records),50)
        self.assertGreater(self.app.history_list.winfo_reqheight(),240)
        self.assertFalse(hasattr(self.app,"history_canvas"))
        self.assertFalse(self.app.history_editor.winfo_manager())
        self.app.toggle_history_editor();self.app.update()
        self.assertLess(self.app.history_editor.winfo_rooty(),self.app.history_list.winfo_rooty())


    def test_release_cards_use_two_columns_and_collapsed_notes(self):
        self.app.geometry('1060x730');self.app.update()
        cards=self.app.release_cards.cards
        self.assertEqual(self.app.release_cards.columns,2)
        self.assertEqual([int(card.grid_info()['column']) for card in cards[:2]],[0,1])
        self.assertTrue(all(not card.note.winfo_manager() for card in cards))
        self.assertLess(cards[0].winfo_width(),self.app.player.winfo_width()*0.6)
        cards[0].files_toggle.invoke();self.app.update()
        self.assertTrue(cards[0].note.winfo_manager())
        cards[0].files_toggle.invoke();self.app.update()
        self.assertFalse(cards[0].note.winfo_manager())

    def test_install_panel_precedes_versions_and_cart_survives_browsing(self):
        children=self.app.player.pack_slaves()
        self.assertLess(children.index(self.app.install_panel),children.index(self.app.release_cards))
        self.app.pick_install_file('text','t1',True)
        self.app.pick_install_file('text','tb',True)
        self.app.release_var.set('r1');self.app.render_components()
        self.assertEqual(self.app.install_choices['text'],'tb')
        self.assertEqual([label.cget('text') for label in self.app.cart_file_labels.values()].count('dictionary.ipf'),1)
        self.assertTrue(all(not card.title.winfo_manager() for card in self.app.release_cards.cards))
        self.assertTrue(all(not card.file_body.winfo_manager() for card in self.app.release_cards.cards))

    def test_select_all_updates_cart_and_corner_without_downloading(self):
        card=next(card for card in self.app.release_cards.cards if card.release['id']=='r2')
        with patch.object(self.app.client,'fetch') as fetch:
            card.select_all.invoke()
            fetch.assert_not_called()
        self.assertEqual(self.app.install_choices,{'text':'t2','map':'m1'})
        self.assertIn('已選 2 項',card.selection_badge.cget('text'))
        self.app.pick_install_file('text','t2',False)
        self.assertIn('已選 1 項',card.selection_badge.cget('text'))
        self.assertNotIn('text',self.app.cart_file_labels)

    def test_card_installation_marker_is_independent_of_queued_selection(self):
        with patch.object(self.app,'installed_state',return_value={'components':{'text':'t2','map':'m1'}}):
            self.app.render_components()
        card=next(card for card in self.app.release_cards.cards if card.release['id']=='r2')
        self.assertEqual(card.installed_badge.cget('text'),'● 目前已安裝')
        self.assertNotEqual(card.selection_badge.cget('text'),card.installed_badge.cget('text'))

    def test_withdrawn_version_delete_requires_inline_confirmation(self):
        self.app.cat['releases'][0].update(author_id='A',withdrawn=True)
        self.app.logged_in({'uid':'A','admin':True,'grant':{}})
        self.app.history_var.set('r1');self.app.select_history_release()
        self.assertFalse(self.app.history_delete.instate(['disabled']))
        with patch.object(self.app.client,'request',return_value={}) as request,patch.object(self.app,'refresh'),patch.object(self.app,'job',side_effect=lambda label,work,done:done(work())):
            self.app.act_release('delete');request.assert_not_called()
            self.assertTrue(self.app.delete_confirmation.winfo_manager())
            self.app.act_release('delete',confirmed=True)
            request.assert_called_once_with('/release',{'id':'r1','action':'delete'})
        self.app.history_var.set('r2');self.app.select_history_release()
        self.assertTrue(self.app.history_delete.instate(['disabled']))

    def test_release_cards_show_explicit_utc8_publish_time(self):
        self.assertIn('UTC+8',self.app.release_cards.cards[0].meta.cget('text'))
        self.assertIn('上架 ',self.app.release_cards.cards[0].meta.cget('text'))


    def test_single_expansion_shows_files_and_notes_and_remove_returns_to_empty(self):
        card=self.app.release_cards.cards[0]
        self.assertFalse(card.toggle.winfo_manager())
        card.files_toggle.invoke();self.app.update()
        self.assertTrue(card.file_body.winfo_manager());self.assertTrue(card.note.winfo_manager())
        card.files_toggle.invoke();self.app.update()
        self.assertFalse(card.file_body.winfo_manager());self.assertFalse(card.note.winfo_manager())
        self.app.pick_install_file('text','t2',True)
        self.assertEqual(len(self.app.cart_file_labels),1)
        self.app.cart_remove_buttons['text'].invoke()
        self.assertEqual(self.app.install_choices,{})
        self.assertEqual(self.app.cart_file_labels,{})
        self.assertTrue(self.app.install_button.instate(['disabled']))
        self.assertFalse(self.app.restore_panel.winfo_manager())


    def test_quick_version_browser_expands_without_adding_files(self):
        self.app.open_release('r2');self.app.update()
        card=next(card for card in self.app.release_cards.cards if card.release['id']=='r2')
        self.assertTrue(card.file_body.winfo_manager());self.assertTrue(card.note.winfo_manager())
        self.assertEqual(self.app.install_choices,{})
        self.assertTrue(self.app.install_button.instate(['disabled']))

    def test_desktop_notice_is_visible_until_acknowledged(self):
        from geland.core import atomic_json,read_json
        import sys
        atomic_json(self.app.client.home/'desktop-shortcut.json',{'target':sys.executable,'notified':False})
        self.app.show_shortcut_notice('桌面捷徑已建立','之後可從桌面「GEland 漢化管理器」開啟。')
        self.app.update()
        self.assertTrue(self.app.shortcut_notice.winfo_ismapped())
        button=next(w for w in self.app.shortcut_notice.winfo_children() if w.winfo_class()=='TButton')
        button.invoke()
        self.assertTrue(read_json(self.app.client.home/'desktop-shortcut.json')['notified'])
        self.assertFalse(self.app.shortcut_notice.winfo_exists())


    def test_player_options_start_collapsed_and_details_are_removed(self):
        self.app.update()
        self.assertFalse(self.app.player_options.winfo_manager())
        self.assertFalse(hasattr(self.app,'player_details_toggle'))
        self.app.toggle_player_options();self.app.update()
        self.assertEqual(self.app.player_options.winfo_manager(),'pack')
        self.app.toggle_player_options();self.app.update()
        self.assertFalse(self.app.player_options.winfo_manager())
