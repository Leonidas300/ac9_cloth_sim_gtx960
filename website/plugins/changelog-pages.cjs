// Generate the English release history at build time; validate the Japanese source.
const fs = require('node:fs');
const path = require('node:path');
const EMPTY_JA = '---\ntitle: 更新履歴\nsidebar_position: 9\n---\n\n# 更新履歴\n\n公開版の変更点を掲載します。\n';

function versions(text) {
  return [...text.matchAll(/^## \[?(\d+\.\d+\.\d+)\]?[^\n]*$/gm)].map(m => m[1]);
}

function releaseBody(text) {
  // The bilingual guide starts at 0.6.0. Never publish the Unreleased draft.
  const sections = text.split(/(?=^## )/m);
  return sections.filter(s => {
    const match = /^## \[?(\d+)\.(\d+)\.(\d+)\]?[^\n]*/.exec(s);
    return match && (Number(match[1]) > 0 || Number(match[2]) >= 6)
      && !/^## [^\n]*\bUnreleased\b/i.test(s);
  }).map(s => s.trim()).join('\n\n');
}

function checkVersions(english, japanese) {
  const en = versions(english), ja = versions(japanese);
  if (new Set(en).size !== en.length || new Set(ja).size !== ja.length || JSON.stringify(en) !== JSON.stringify(ja)) {
    throw new Error(`Changelog versions/order differ: English ${en}, Japanese ${ja}`);
  }
}

function checkApproval(source, japanese, approved) {
  if (approved) return;
  const unreleased = source.split(/(?=^## )/m).find(s => /^## \[Unreleased\][ \t]*\r?\n/.test(s));
  if (unreleased && unreleased.replace(/^## [^\n]*\n/, '').trim()) {
    throw new Error('Changelog owner approval is pending: Unreleased must be empty');
  }
  const hasRelease = versions(source).some(v => {
    const [major, minor] = v.split('.').map(Number);
    return major > 0 || minor >= 6;
  });
  if (hasRelease || japanese.replace(/\r\n/g, '\n').trim() !== EMPTY_JA.trim()) {
    throw new Error('Changelog owner approval is pending: only the empty bilingual pages are allowed');
  }
}

// Only the newest version's section is checked against today's catalog: an older section names the screen as it was
// when that version was published, and a name renamed since (in the catalog no longer) is not an error there.
function newestSection(japanese) {
  return japanese.split(/(?=^## )/m).find(s => /^## \[?\d+\.\d+\.\d+/.test(s)) || '';
}

function checkTerms(text, catalog) {
  const names = new Set(['自己接触', '物理エンジン']);
  for (const line of catalog.split('\n').filter(s => s.startsWith('|'))) {
    for (const cell of line.replace(/^\||\|$/g, '').split('|')) {
      for (const part of cell.split('→')) names.add(part.trim().replace(/…+$/, '').trim());
    }
  }
  for (const match of text.matchAll(/「([^」]+)」/g)) {
    const term = match[1];
    if (names.has(term)) continue;
    if (/\d/.test(term)) {
      const pattern = term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\d+/g, '\\{[^}]*\\}');
      if ([...names].some(n => new RegExp(`^${pattern}$`).test(n))) continue;
    }
    throw new Error(`Unknown Japanese changelog UI name: 「${term}」`);
  }
}

function generateChangelogPages(root) {
  if (!fs.existsSync(path.join(root, 'docs/en')) || !fs.existsSync(path.join(root, 'docs/ja'))) return;
  const source = fs.readFileSync(path.join(root, 'CHANGELOG.md'), 'utf8');
  const english = releaseBody(source);
  const japanese = fs.readFileSync(path.join(root, 'docs/ja/changelog.md'), 'utf8');
  const scope = JSON.parse(fs.readFileSync(path.join(root, '.github/release_scope.json'), 'utf8'));
  const remaining = scope.publication?.remaining;
  if (!Array.isArray(remaining)) throw new Error('Missing changelog approval state');
  checkApproval(source, japanese, !remaining.includes('changelog_owner_approval'));
  checkVersions(english, japanese);
  checkTerms(newestSection(japanese), fs.readFileSync(path.join(root, 'docs/ui_text_catalog.md'), 'utf8'));
  const page = '---\ntitle: Changelog\nsidebar_position: 9\n---\n\n# Changelog\n\n'
    + (english || 'Changes in published releases are listed here.') + '\n';
  fs.writeFileSync(path.join(root, 'docs/en/changelog.md'), page);
  return {versions: versions(english)};
}

module.exports = {newestSection, EMPTY_JA, versions, releaseBody, checkVersions, checkTerms, checkApproval, generateChangelogPages};
