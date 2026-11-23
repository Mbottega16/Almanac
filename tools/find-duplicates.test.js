const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const {
  normalizeUrl,
  isTrackingParam,
  findDuplicates,
  loadDataset,
  DEFAULT_TRACKING_PARAMS,
} = require('./find-duplicates');

test('normalizeUrl - protocol stripping', () => {
  assert.equal(
    normalizeUrl('http://example.com/lesson'),
    'example.com/lesson'
  );
  assert.equal(
    normalizeUrl('https://example.com/lesson'),
    'example.com/lesson'
  );
  assert.equal(
    normalizeUrl('//example.com/lesson'),
    'example.com/lesson'
  );
  assert.equal(
    normalizeUrl('HTTP://EXAMPLE.COM/lesson'),
    'example.com/lesson'
  );
  assert.equal(
    normalizeUrl('example.com/lesson'),
    'example.com/lesson'
  );
});

test('normalizeUrl - www prefix stripping', () => {
  assert.equal(
    normalizeUrl('https://www.example.com/math'),
    'example.com/math'
  );
  assert.equal(
    normalizeUrl('https://www2.example.com/math'),
    'example.com/math'
  );
  assert.equal(
    normalizeUrl('https://WWW.EXAMPLE.COM/math'),
    'example.com/math'
  );
  // Multi-level TLDs
  assert.equal(
    normalizeUrl('https://www.example.co.uk/science'),
    'example.co.uk/science'
  );
  // Distinct subdomains should NOT be stripped
  assert.equal(
    normalizeUrl('https://portal.example.com/math'),
    'portal.example.com/math'
  );
  assert.equal(
    normalizeUrl('https://learn.khanacademy.org/math'),
    'learn.khanacademy.org/math'
  );
  // Domain where 'www' is the domain name itself, not a prefix
  assert.equal(
    normalizeUrl('https://www.com/about'),
    'www.com/about'
  );
});

test('normalizeUrl - tracking parameter removal', () => {
  // Common analytics & advertising params
  const dirtyUrl =
    'https://example.com/page?utm_source=newsletter&utm_medium=email&utm_campaign=fall2026&utm_term=ed&utm_content=v1&fbclid=IwAR123&gclid=Cj0K456&ref=blog&source=feed';
  assert.equal(normalizeUrl(dirtyUrl), 'example.com/page');

  // Ad platforms and social click IDs
  assert.equal(
    normalizeUrl('https://example.com/article?msclkid=xyz&twclid=123&igshid=abc'),
    'example.com/article'
  );
  assert.equal(
    normalizeUrl('https://example.com/article?mc_cid=111&mc_eid=222&mkt_tok=333'),
    'example.com/article'
  );
  assert.equal(
    normalizeUrl('https://example.com/article?_hsenc=aaa&_hsmi=bbb&hsCtaTracking=ccc'),
    'example.com/article'
  );
  assert.equal(
    normalizeUrl('https://www.youtube.com/watch?v=dQw4w9WgXcQ&si=trackingToken123'),
    'youtube.com/watch?v=dQw4w9WgXcQ'
  );

  // Custom prefix tracking
  assert.equal(
    normalizeUrl('https://example.com/article?at_custom1=foo&at_custom2=bar'),
    'example.com/article'
  );
});

test('normalizeUrl - preserves meaningful query parameters and sorts them', () => {
  // Query parameters that matter should be retained
  assert.equal(
    normalizeUrl('https://example.com/search?q=fractions&grade=4'),
    'example.com/search?grade=4&q=fractions'
  );
  // Sort order makes URL matching order-independent
  assert.equal(
    normalizeUrl('https://example.com/search?grade=4&q=fractions'),
    normalizeUrl('https://example.com/search?q=fractions&grade=4')
  );
  // Strips tracking params while retaining valid query params
  assert.equal(
    normalizeUrl('https://example.com/lesson?grade=5&utm_source=twitter&subject=math'),
    'example.com/lesson?grade=5&subject=math'
  );
});

test('normalizeUrl - trailing slashes and hash fragments', () => {
  // Trailing slash stripping
  assert.equal(
    normalizeUrl('https://example.com/path/to/resource/'),
    'example.com/path/to/resource'
  );
  assert.equal(
    normalizeUrl('https://example.com/path/to/resource'),
    'example.com/path/to/resource'
  );
  // Root path trailing slash
  assert.equal(normalizeUrl('https://example.com/'), 'example.com');
  assert.equal(normalizeUrl('https://example.com'), 'example.com');

  // Duplicate path slashes collapsed
  assert.equal(
    normalizeUrl('https://example.com//lessons///fractions/'),
    'example.com/lessons/fractions'
  );

  // Hash fragments stripped
  assert.equal(
    normalizeUrl('https://example.com/lesson#curriculum-alignment'),
    'example.com/lesson'
  );
  assert.equal(
    normalizeUrl('https://example.com/lesson?q=test#heading-1'),
    'example.com/lesson?q=test'
  );
});

test('normalizeUrl - port handling', () => {
  // Default ports stripped
  assert.equal(normalizeUrl('http://example.com:80/lesson'), 'example.com/lesson');
  assert.equal(normalizeUrl('https://example.com:443/lesson'), 'example.com/lesson');
  // Non-default port retained
  assert.equal(normalizeUrl('https://example.com:8443/lesson'), 'example.com:8443/lesson');
});

test('normalizeUrl - custom protocols (almanac-original)', () => {
  assert.equal(
    normalizeUrl('almanac-original://prek/all-about-me'),
    'almanac-original://prek/all-about-me'
  );
  assert.equal(
    normalizeUrl('almanac-original://prek/all-about-me/'),
    'almanac-original://prek/all-about-me'
  );
  assert.equal(
    normalizeUrl('almanac-original://prek/all-about-me?utm_source=test'),
    'almanac-original://prek/all-about-me'
  );
});

test('isTrackingParam helper', () => {
  assert.equal(isTrackingParam('utm_source'), true);
  assert.equal(isTrackingParam('UTM_CAMPAIGN'), true);
  assert.equal(isTrackingParam('fbclid'), true);
  assert.equal(isTrackingParam('gclid'), true);
  assert.equal(isTrackingParam('si'), true);
  assert.equal(isTrackingParam('id'), false);
  assert.equal(isTrackingParam('page'), false);
  assert.equal(isTrackingParam('topic'), false);
  assert.equal(isTrackingParam('custom_arg', ['custom_arg']), true);
});

test('findDuplicates - detects exact duplicates', () => {
  const dataset = [
    { id: 101, title: 'Item A', link: 'https://example.com/resource' },
    { id: 102, title: 'Item B', link: 'https://example.com/resource' },
    { id: 103, title: 'Item C', link: 'https://example.com/other' },
  ];

  const report = findDuplicates(dataset);
  assert.equal(report.summary.totalResources, 3);
  assert.equal(report.summary.totalDuplicatePairs, 1);
  assert.equal(report.summary.exactDuplicatePairs, 1);
  assert.equal(report.summary.normalizedDuplicatePairs, 0);

  const pair = report.duplicates[0];
  assert.equal(pair.id1, 101);
  assert.equal(pair.id2, 102);
  assert.equal(pair.matchType, 'exact');
  assert.equal(pair.normalizedUrl, 'example.com/resource');
});

test('findDuplicates - detects normalized duplicates with different protocols, www, tracking, and slashes', () => {
  const dataset = [
    {
      id: 1,
      title: 'CommonLit Collection',
      link: 'http://www.commonlit.org/texts?utm_source=google&page=1#header',
    },
    {
      id: 2,
      title: 'CommonLit Texts',
      link: 'https://commonlit.org/texts/?page=1',
    },
    {
      id: 3,
      title: 'Unrelated Resource',
      link: 'https://commonlit.org/about',
    },
  ];

  const report = findDuplicates(dataset);
  assert.equal(report.summary.totalResources, 3);
  assert.equal(report.summary.totalDuplicatePairs, 1);
  assert.equal(report.summary.exactDuplicatePairs, 0);
  assert.equal(report.summary.normalizedDuplicatePairs, 1);

  const pair = report.duplicates[0];
  assert.equal(pair.id1, 1);
  assert.equal(pair.id2, 2);
  assert.equal(pair.matchType, 'normalized');
  assert.equal(pair.normalizedUrl, 'commonlit.org/texts?page=1');
  assert.equal(pair.item1.title, 'CommonLit Collection');
  assert.equal(pair.item2.title, 'CommonLit Texts');
});

test('findDuplicates - handles clusters with >2 duplicates correctly', () => {
  const dataset = [
    { id: 10, title: 'Doc 1', link: 'http://example.com/doc' },
    { id: 20, title: 'Doc 2', link: 'https://www.example.com/doc/' },
    { id: 30, title: 'Doc 3', link: 'https://example.com/doc?utm_medium=cpc' },
  ];

  const report = findDuplicates(dataset);
  assert.equal(report.summary.duplicateGroupsCount, 1);
  // 3 items produce 3 unique pairs: (10,20), (10,30), (20,30)
  assert.equal(report.summary.totalDuplicatePairs, 3);
  assert.deepEqual(report.groups[0].ids, [10, 20, 30]);
});

test('findDuplicates - generates fallback 1-based IDs if id is absent', () => {
  const dataset = [
    { title: 'Resource 1', link: 'https://example.com/foo' },
    { title: 'Resource 2', link: 'http://www.example.com/foo/' },
  ];

  const report = findDuplicates(dataset);
  assert.equal(report.summary.totalDuplicatePairs, 1);
  assert.equal(report.duplicates[0].id1, 1);
  assert.equal(report.duplicates[0].id2, 2);
});

test('findDuplicates - verifies known LOC duplicate pairs in almanac-seed.json', () => {
  const seedFile = path.join(__dirname, '..', 'backend', 'seed', 'almanac-seed.json');
  const items = loadDataset(seedFile);
  const report = findDuplicates(items);

  assert.equal(report.summary.totalResources, items.length);
  // Exactly 2 known LOC link duplicate pairs documented in AGENTS.md
  assert.equal(report.summary.duplicateGroupsCount, 2);
  assert.equal(report.summary.totalDuplicatePairs, 2);
  assert.equal(report.summary.exactDuplicatePairs, 0);
  assert.equal(report.summary.normalizedDuplicatePairs, 2);

  const matchedUrls = report.groups.map(g => g.normalizedUrl).sort();
  assert.deepEqual(matchedUrls, [
    'loc.gov/classroom-materials/civil-rights-movement',
    'loc.gov/classroom-materials/immigration-challenges-for-new-americans',
  ]);

  // Check that IDs match the 1-based indices in the seed file
  const group1 = report.groups.find(g => g.normalizedUrl.includes('civil-rights-movement'));
  assert.deepEqual(group1.ids, [1101, 1147]);

  const group2 = report.groups.find(g => g.normalizedUrl.includes('immigration-challenges'));
  assert.deepEqual(group2.ids, [1100, 1148]);
});
