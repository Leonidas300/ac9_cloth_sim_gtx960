"""The links from the add-on to its manual (core/manual_pages.py, manual_links.py) open pages that exist.

Why: a released add-on keeps the addresses it was built with. A page renamed on the site later breaks the button in
every copy already installed, so each page named here must exist in every language of docs_languages.json, and each
panel named must be a top panel of the add-on (a renamed class would silently lose its button).

Also: the language table lists only languages whose manual folder exists, the site address is the manifest's
website, and a Blender locale goes to its language (exact, then the language part, else the default).

Run: python tests/test_manual_links.py (from the add-on folder; no Blender). The pages are checked when the
repository's docs/ folder is next to the add-on folder (the source repositories); a distribution ZIP has no docs/."""
import ast
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(HERE))
from ac9_cloth_sim.core import manual_pages as MP  # noqa: E402

DOCS = os.path.join(os.path.dirname(HERE), 'docs')


def _top_panels():
    """Class name -> True for every Panel class of the add-on without a bl_parent_id."""
    out = {}
    for name in os.listdir(HERE):
        if not name.endswith('.py'):
            continue
        tree = ast.parse(open(os.path.join(HERE, name), encoding='utf-8').read())
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name.startswith('AC9_PT_'):
                parent = any(isinstance(s, ast.Assign) and getattr(s.targets[0], 'id', None) == 'bl_parent_id'
                             for s in node.body)
                out[node.name] = not parent
    return out


class ManualLinks(unittest.TestCase):
    def test_panels_are_top_panels(self):
        panels = _top_panels()
        for name in MP.PANEL_PAGES:
            self.assertIn(name, panels, f'{name} is not a panel of the add-on')
            self.assertTrue(panels[name], f'{name} is a sub-panel: its header has no room for the button')

    @unittest.skipUnless(os.path.isdir(DOCS), 'no docs/ next to the add-on (distribution ZIP)')
    def test_pages_exist_in_every_language(self):
        table = MP.languages()
        for row in table['languages']:
            folder = os.path.join(DOCS, row['site'])
            self.assertTrue(os.path.isdir(folder), f'docs/{row["site"]} is missing')
            for page in sorted(set(MP.PANEL_PAGES.values())):
                self.assertTrue(os.path.isfile(os.path.join(folder, page + '.md')),
                                f'docs/{row["site"]}/{page}.md is missing')

    def test_site_is_the_manifest_website(self):
        # the development manifest has no website line; the published one has (the publishing tools write it)
        text = open(os.path.join(HERE, 'blender_manifest.toml'), encoding='utf-8').read()
        found = re.search(r'^website = "([^"]+)"', text, re.M)
        if found is None:
            self.skipTest('no website in this manifest')
        self.assertEqual(found.group(1), MP.SITE)

    def test_languages(self):
        table = {'default': 'en', 'languages': [
            {'site': 'en', 'blender': ['en_US', 'en_GB', 'en']},
            {'site': 'ja', 'blender': ['ja_JP', 'ja']},
            {'site': 'zh-Hans', 'blender': ['zh_HANS']},
            {'site': 'fr', 'blender': ['fr_FR']},
        ]}
        cases = {'ja_JP': 'ja', 'en_GB': 'en', 'zh_HANS': 'zh-Hans', 'zh_HANT': 'en', 'fr_CA': 'fr',
                 'de_DE': 'en', '': 'en', None: 'en'}
        for locale, lang in cases.items():
            self.assertEqual(MP.site_language(locale, table), lang, locale)
        self.assertEqual(MP.page_url('features/run', 'ja_JP', table), MP.SITE + 'ja/features/run/')
        self.assertEqual(MP.page_url('features/run', 'en_US', table), MP.SITE + 'features/run/')
        self.assertEqual(MP.page_url('', 'zh_HANS', table), MP.SITE + 'zh-Hans/')
        self.assertEqual(MP.page_url('', 'ko_KR', table), MP.SITE)

    def test_shipped_table(self):
        table = MP.languages()
        sites = [row['site'] for row in table['languages']]
        self.assertIn(table['default'], sites)
        self.assertEqual(len(sites), len(set(sites)))
        self.assertEqual(MP.site_language('ja_JP'), 'ja')


if __name__ == '__main__':
    unittest.main()
