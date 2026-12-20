// Desktop-package SECURITY HOLD contract (issue #293).
// The legacy NW.js + NSIS release workflow is RETIRED. This test no longer
// asserts the retired packaging contents; it guards the hold itself so the
// flagged installer path cannot be silently restored. Approved by Ender
// 2026-12-20. Restoring any packaging step requires explicit source,
// Defender, rights and creator review per issue #293.
const fs = require('fs');
const path = require('path');

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const workflow = fs.readFileSync(
  path.join(__dirname, '..', '.github', 'workflows', 'desktop-package.yml'),
  'utf8'
);

// Hold identity and provenance markers.
assert(workflow.includes('SECURITY HOLD'),
  'desktop workflow must declare the security hold');
assert(workflow.includes('RETIRED'),
  'desktop workflow must state the NW.js/NSIS workflow is retired');
assert(workflow.includes('#293'),
  'desktop workflow must reference security issue #293');
assert(workflow.includes('0a5479ff5ed551d205444e4b90fc1cc754f8c032'),
  'desktop workflow must pin the immutable historical blob');
assert(workflow.includes('name: Legacy NW.js Windows release \u2014 BLOCKED') ||
       workflow.includes('BLOCKED'),
  'desktop workflow name must mark the release blocked');
assert(workflow.includes('LEGACY_NWJS_RELEASE_STATUS=DISABLED'),
  'desktop workflow must report the legacy release disabled');

// Trigger surface: manual refusal + PR hold verification only.
assert(workflow.includes('workflow_dispatch:'),
  'desktop workflow manual dispatch must remain for explicit refusal');
assert(workflow.includes('pull_request:'),
  'desktop workflow PR trigger must remain to verify the hold');
assert(!/^\s*push:/m.test(workflow),
  'desktop workflow must have no push trigger');
assert(!workflow.includes('tags:'),
  'desktop workflow must have no tag trigger');

// Least privilege: read-only token, no release write.
assert(workflow.includes('permissions:'),
  'desktop workflow must declare explicit permissions');
assert(workflow.includes('contents: read'),
  'desktop workflow token must be contents:read');
assert(!workflow.includes('contents: write'),
  'desktop workflow must not grant contents:write');

// Refusal behavior.
assert(workflow.includes('Refuse manual execution'),
  'desktop workflow must refuse manual execution');
assert(workflow.includes('exit 1'),
  'desktop workflow manual dispatch must fail closed');
assert(workflow.includes('Verify security hold when reviewing this file'),
  'desktop workflow PR run must verify the hold');

// No packaging/installer/release steps may return under the hold.
for (const forbidden of [
  'npm ci', 'npm install', 'package:windows', 'makensis', 'nw-builder',
  'Aetherwake-Setup.exe', 'Aetherwake-Windows.zip', 'SHA256SUMS.txt',
  'actions/upload-artifact', 'actions/download-artifact',
  'softprops/action-gh-release', 'gh release', 'windows-2022'
]) {
  assert(!workflow.includes(forbidden),
    'security hold violated: desktop workflow must not contain ' + forbidden);
}


// Current-source consumption (legacy-runtime-source-identity contract):
// the present runtime is tosailthestarrysky.js; the held workflow must not
// package, stage, or reference it while the #293 security hold stands.
const currentSource = fs.readFileSync(
  path.join(__dirname, '..', 'tosailthestarrysky.js'), 'utf8');
assert(currentSource.includes('this.resolveTurn = function'),
  'current runtime source tosailthestarrysky.js must be present and readable');
assert(!workflow.includes('tosailthestarrysky.js'),
  'security hold violated: desktop workflow must not package current source');
console.log('desktop-package security-hold contract: PASS');
