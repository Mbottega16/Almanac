const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const fs = require('fs');
const os = require('os');
const {
  toKebabCase,
  normalizeTags,
  normalizeResourceEntry,
  normalizeFixtureData,
  normalizeFixtureFile,
  scanAndNormalizeFixtures,
} = require('./normalize-tags');

test('toKebabCase - standard cases', () => {
  assert.equal(toKebabCase('K-12 Math'), 'k-12-math');
  assert.equal(toKebabCase('Science Experiments'), 'science-experiments');
  assert.equal(toKebabCase('Hands-On'), 'hands-on');
  assert.equal(toKebabCase('reading comprehension'), 'reading-comprehension');
  assert.equal(toKebabCase('STEM/STEAM'), 'stem-steam');
  assert.equal(toKebabCase('science_experiments'), 'science-experiments');
  assert.equal(toKebabCase('ScienceExperiments'), 'science-experiments');
  assert.equal(toKebabCase('HTMLParser'), 'html-parser');
  assert.equal(toKebabCase('3D-Printing'), '3d-printing');
  assert.equal(toKebabCase('Pre-K'), 'pre-k');
  assert.equal(toKebabCase('u.s. history'), 'u-s-history');
  assert.equal(toKebabCase('math'), 'math');
});

test('toKebabCase - delimiters and whitespace', () => {
  assert.equal(toKebabCase('  K-12   Math  '), 'k-12-math');
  assert.equal(toKebabCase('---k-12-math---'), 'k-12-math');
  assert.equal(toKebabCase('Science & Technology'), 'science-technology');
  assert.equal(toKebabCase('Math / Geometry (3D)'), 'math-geometry-3d');
  assert.equal(toKebabCase(''), '');
  assert.equal(toKebabCase('   '), '');
  assert.equal(toKebabCase(null), '');
});

test('normalizeTags - deduplication and alphabetical sorting', () => {
  const input = [
    'Science Experiments',
    'k-12-math',
    'Science Experiments',
    'Algebra',
    'K-12 Math',
    'Hands-On',
    '',
    '   ',
  ];
  const expected = [
    'algebra',
    'hands-on',
    'k-12-math',
    'science-experiments',
  ];
  assert.deepEqual(normalizeTags(input), expected);
});

test('normalizeResourceEntry - preserves other schema keys', () => {
  const entry = {
    id: 101,
    title: 'Interactive Geometry Lab',
    url: 'https://example.edu/math/lab',
    format: 'activity',
    tags: ['K-12 Math', 'Geometry', 'k-12-math'],
  };
  const { entry: updated, changed } = normalizeResourceEntry(entry);
  assert.equal(changed, true);
  assert.equal(updated.id, 101);
  assert.equal(updated.title, 'Interactive Geometry Lab');
  assert.equal(updated.url, 'https://example.edu/math/lab');
  assert.equal(updated.format, 'activity');
  assert.deepEqual(updated.tags, ['geometry', 'k-12-math']);
});

test('normalizeFixtureData - array and resources wrapper formats', () => {
  // 1. Array format
  const arrayData = [
    { id: 1, tags: ['Science Experiments', 'Hands-On'] },
    { id: 2, tags: ['k-12-math'] },
  ];
  const res1 = normalizeFixtureData(arrayData);
  assert.equal(res1.changed, true);
  assert.equal(res1.modifiedCount, 1);
  assert.deepEqual(res1.data[0].tags, ['hands-on', 'science-experiments']);

  // 2. Resources wrapper format
  const wrapperData = {
    metadata: { version: '1.0' },
    resources: [{ id: 10, tags: ['Reading Comprehension'] }],
  };
  const res2 = normalizeFixtureData(wrapperData);
  assert.equal(res2.changed, true);
  assert.equal(res2.modifiedCount, 1);
  assert.deepEqual(res2.data.resources[0].tags, ['reading-comprehension']);
  assert.deepEqual(res2.data.metadata, { version: '1.0' });
});

test('normalizeFixtureFile - in-place update and roundtrip', () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'almanac-test-'));
  const filePath = path.join(tmpDir, 'test.json');
  const initial = [
    {
      id: 'fixture-01',
      title: 'Chemistry Slime',
      url: 'https://example.org/slime',
      tags: ['Science Experiments', 'science-experiments', 'K-12 Math'],
      format: 'lesson',
    },
  ];
  fs.writeFileSync(filePath, JSON.stringify(initial, null, 4), 'utf-8');

  const fileRes = normalizeFixtureFile(filePath, true);
  assert.equal(fileRes.changed, true);
  assert.equal(fileRes.totalEntries, 1);
  assert.equal(fileRes.modifiedEntries, 1);

  const reloaded = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
  assert.deepEqual(reloaded[0].tags, ['k-12-math', 'science-experiments']);

  // Second run on clean file reports no change
  const fileRes2 = normalizeFixtureFile(filePath, true);
  assert.equal(fileRes2.changed, false);
  assert.equal(fileRes2.modifiedEntries, 0);

  fs.rmSync(tmpDir, { recursive: true, force: true });
});
