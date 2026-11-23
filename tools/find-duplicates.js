#!/usr/bin/env node

/**
 * tools/find-duplicates.js
 *
 * Standalone offline duplicate detection script for Almanac resource seed datasets.
 * Detects exact and normalized URL duplicates (stripping protocols, www prefixes,
 * and tracking parameters) and outputs a structured JSON report listing duplicate
 * pairs with IDs.
 *
 * Usage:
 *   node tools/find-duplicates.js [options] [dataset-files...]
 *
 * Examples:
 *   node tools/find-duplicates.js
 *   node tools/find-duplicates.js backend/seed/almanac-seed.json
 *   node tools/find-duplicates.js --output duplicates-report.json
 *   node tools/find-duplicates.js --strict
 */

const fs = require('fs');
const path = require('path');

/**
 * Default tracking parameters commonly appended to URLs for analytics, advertising,
 * social media, and campaign attribution.
 */
const DEFAULT_TRACKING_PARAMS = new Set([
  // Google Analytics & Advertising
  'gclid', 'gclsrc', 'dclid', 'wbraid', 'gbraid', '_ga', '_gl',
  // Meta / Facebook
  'fbclid',
  // Microsoft / Bing
  'msclkid', 'cvid',
  // Twitter / X
  'twclid',
  // Instagram
  'igshid',
  // Mailchimp & Email
  'mc_cid', 'mc_eid',
  // HubSpot
  '_hsenc', '_hsmi', 'hsctatracking',
  // Marketo
  'mkt_tok',
  // LinkedIn
  'trk', 'trkemail',
  // Yandex
  'yclid',
  // Affiliate / Attribution networks
  'zanpid', 's_kwcid', '_openstat', 'spm', 'ndclid',
  // Referrals
  'ref', 'ref_src', 'ref_url', 'referrer', 'source',
  // YouTube share tracking
  'si',
]);

const TRACKING_PREFIXES = [
  'utm_',
  'at_custom',
];

/**
 * Check if a query parameter key is a known tracking parameter.
 *
 * @param {string} paramName
 * @param {string[]} [customTrackingParams=[]]
 * @returns {boolean}
 */
function isTrackingParam(paramName, customTrackingParams = []) {
  if (!paramName) return false;
  const lower = paramName.toLowerCase();
  if (DEFAULT_TRACKING_PARAMS.has(lower)) return true;
  if (customTrackingParams.map(p => p.toLowerCase()).includes(lower)) return true;
  for (const prefix of TRACKING_PREFIXES) {
    if (lower.startsWith(prefix)) return true;
  }
  return false;
}

/**
 * Normalize a URL for duplicate detection:
 * - Strips protocols (http://, https://, //) by default
 * - Strips www prefixes (www., www2., etc.) when part of domain
 * - Strips tracking parameters (utm_*, fbclid, gclid, etc.)
 * - Strips trailing slashes
 * - Strips URL fragments / hashes
 * - Normalizes default ports (:80, :443)
 * - Sorts remaining query parameters alphabetically
 * - Lowercases hostname
 *
 * @param {string} rawUrl
 * @param {object} [options={}]
 * @returns {string}
 */
function normalizeUrl(rawUrl, options = {}) {
  const {
    stripProtocol = true,
    stripWww = true,
    stripTrackingParams = true,
    stripHash = true,
    stripTrailingSlash = true,
    sortQueryParams = true,
    lowercaseHost = true,
    lowercasePath = false,
    customTrackingParams = [],
    stripAllProtocols = false,
  } = options;

  if (rawUrl === null || rawUrl === undefined) return '';
  let str = String(rawUrl).trim();
  if (!str) return '';

  // 1. Strip hash / fragment
  if (stripHash) {
    const hashIdx = str.indexOf('#');
    if (hashIdx !== -1) {
      str = str.slice(0, hashIdx).trim();
    }
  }

  // 2. Identify protocol / scheme
  const schemeMatch = str.match(/^([a-zA-Z][a-zA-Z0-9+.-]*):(\/\/)?/);
  const scheme = schemeMatch ? schemeMatch[1].toLowerCase() : '';
  const isWebScheme = !scheme || scheme === 'http' || scheme === 'https';

  // For non-web schemes (e.g. almanac-original://, mailto:), preserve custom scheme
  // unless stripAllProtocols is set
  if (!isWebScheme && !stripAllProtocols) {
    let rest = str.slice(schemeMatch[0].length);
    let queryPart = '';
    const qIdx = rest.indexOf('?');
    if (qIdx !== -1) {
      queryPart = rest.slice(qIdx + 1);
      rest = rest.slice(0, qIdx);
    }
    if (stripTrailingSlash) {
      rest = rest.replace(/\/+$/, '');
    }
    let qs = '';
    if (queryPart) {
      const searchParams = new URLSearchParams(queryPart);
      if (stripTrackingParams) {
        for (const k of Array.from(searchParams.keys())) {
          if (isTrackingParam(k, customTrackingParams)) {
            searchParams.delete(k);
          }
        }
      }
      if (sortQueryParams) {
        searchParams.sort();
      }
      const s = searchParams.toString();
      if (s) qs = '?' + s;
    }
    return `${scheme}://${rest}${qs}`;
  }

  // 3. Web scheme or protocol-less URL: parse with WHATWG URL
  let urlObj;
  try {
    let parseTarget = str;
    if (str.startsWith('//')) {
      parseTarget = 'https:' + str;
    } else if (!schemeMatch) {
      parseTarget = 'https://' + str;
    }
    urlObj = new URL(parseTarget);
  } catch (err) {
    // Fallback string-based cleanup if WHATWG URL parsing fails
    let fallback = str;
    if (stripProtocol) {
      fallback = fallback.replace(/^(?:[a-zA-Z][a-zA-Z0-9+.-]*:)?\/\//i, '');
    }
    if (stripWww) {
      fallback = fallback.replace(/^www[0-9]*\.(?=.*\.)/i, '');
    }
    if (stripTrailingSlash) {
      fallback = fallback.replace(/\/+$/, '');
    }
    return fallback;
  }

  // 4. Hostname normalization
  let hostname = urlObj.hostname || '';
  if (lowercaseHost) {
    hostname = hostname.toLowerCase();
  }
  if (stripWww) {
    // Only strip www[0-9]*. if followed by at least one more dot (e.g. www.example.com -> example.com, but www.com -> www.com)
    hostname = hostname.replace(/^www[0-9]*\.(?=.*\.)/i, '');
  }

  // 5. Port normalization (remove default 80/443)
  let hostAndPort = hostname;
  if (urlObj.port && urlObj.port !== '80' && urlObj.port !== '443') {
    hostAndPort = `${hostname}:${urlObj.port}`;
  }

  // 6. Pathname normalization
  let pathname = urlObj.pathname || '';
  // Collapse multiple slashes
  pathname = pathname.replace(/\/+/g, '/');
  if (lowercasePath) {
    pathname = pathname.toLowerCase();
  }
  if (stripTrailingSlash) {
    pathname = pathname.replace(/\/+$/, '');
  }
  if (pathname === '/') {
    pathname = '';
  }

  // 7. Query parameters: filter tracking params and sort
  let queryStr = '';
  if (urlObj.search) {
    const searchParams = new URLSearchParams(urlObj.search);
    if (stripTrackingParams) {
      for (const key of Array.from(searchParams.keys())) {
        if (isTrackingParam(key, customTrackingParams)) {
          searchParams.delete(key);
        }
      }
    }
    if (sortQueryParams) {
      searchParams.sort();
    }
    const qs = searchParams.toString();
    if (qs) {
      queryStr = '?' + qs;
    }
  }

  // 8. Reconstruct normalized string
  if (stripProtocol) {
    return `${hostAndPort}${pathname}${queryStr}`;
  } else {
    const finalScheme = (scheme === 'http' || scheme === 'https') ? scheme : 'https';
    return `${finalScheme}://${hostAndPort}${pathname}${queryStr}`;
  }
}

/**
 * Load a dataset JSON file (array of resource objects).
 *
 * @param {string} filePath
 * @returns {Array<object>}
 */
function loadDataset(filePath) {
  const resolved = path.resolve(filePath);
  if (!fs.existsSync(resolved)) {
    throw new Error(`File not found: ${filePath}`);
  }
  const content = fs.readFileSync(resolved, 'utf8');
  let data;
  try {
    data = JSON.parse(content);
  } catch (err) {
    throw new Error(`Invalid JSON in ${filePath}: ${err.message}`);
  }

  let items = [];
  if (Array.isArray(data)) {
    items = data;
  } else if (data && Array.isArray(data.resources)) {
    items = data.resources;
  } else {
    throw new Error(`Unexpected dataset format in ${filePath}: expected array of resources`);
  }

  return items.map(item => ({
    ...item,
    _file: filePath,
  }));
}

/**
 * Detect exact and normalized URL duplicates across resources.
 *
 * @param {Array<object>} resources
 * @param {object} [options={}]
 * @returns {object} structured duplicate report
 */
function findDuplicates(resources, options = {}) {
  const normalizedMap = new Map();
  const exactMap = new Map();
  const processed = [];

  for (let i = 0; i < resources.length; i++) {
    const raw = resources[i];
    // Preserve existing id if present, otherwise assign 1-based index
    const id = (raw.id !== undefined && raw.id !== null) ? raw.id : (i + 1);
    const link = (raw.link || raw.url || '').trim();
    const title = raw.title || '';

    const item = {
      id,
      index: i + 1,
      link,
      title,
      source_site: raw.source_site || null,
      file: raw._file || options.file || null,
    };

    processed.push(item);

    if (!link) continue;

    // Track exact URL occurrences
    if (!exactMap.has(link)) {
      exactMap.set(link, []);
    }
    exactMap.get(link).push(item);

    // Track normalized URL occurrences
    const normUrl = normalizeUrl(link, options);
    if (!normalizedMap.has(normUrl)) {
      normalizedMap.set(normUrl, []);
    }
    normalizedMap.get(normUrl).push(item);
  }

  const duplicatePairs = [];
  const exactPairs = [];
  const normalizedPairs = [];
  const groups = [];

  for (const [normUrl, groupItems] of normalizedMap.entries()) {
    if (groupItems.length < 2) continue;

    const groupIds = groupItems.map(it => it.id);
    const matchTypes = new Set();

    // Create pairwise combinations (i < j)
    for (let i = 0; i < groupItems.length; i++) {
      for (let j = i + 1; j < groupItems.length; j++) {
        const item1 = groupItems[i];
        const item2 = groupItems[j];
        const isExact = (item1.link === item2.link);
        const matchType = isExact ? 'exact' : 'normalized';
        matchTypes.add(matchType);

        const pair = {
          id1: item1.id,
          id2: item2.id,
          matchType,
          normalizedUrl: normUrl,
          item1: {
            id: item1.id,
            title: item1.title,
            link: item1.link,
            index: item1.index,
            ...(item1.file ? { file: item1.file } : {}),
            ...(item1.source_site ? { source_site: item1.source_site } : {}),
          },
          item2: {
            id: item2.id,
            title: item2.title,
            link: item2.link,
            index: item2.index,
            ...(item2.file ? { file: item2.file } : {}),
            ...(item2.source_site ? { source_site: item2.source_site } : {}),
          },
        };

        duplicatePairs.push(pair);
        if (isExact) {
          exactPairs.push(pair);
        } else {
          normalizedPairs.push(pair);
        }
      }
    }

    groups.push({
      normalizedUrl: normUrl,
      count: groupItems.length,
      ids: groupIds,
      matchTypes: Array.from(matchTypes),
      items: groupItems.map(it => ({
        id: it.id,
        title: it.title,
        link: it.link,
        index: it.index,
        ...(it.file ? { file: it.file } : {}),
        ...(it.source_site ? { source_site: it.source_site } : {}),
      })),
    });
  }

  const summary = {
    totalResources: processed.length,
    uniqueNormalizedUrls: normalizedMap.size,
    duplicateGroupsCount: groups.length,
    totalDuplicatePairs: duplicatePairs.length,
    exactDuplicatePairs: exactPairs.length,
    normalizedDuplicatePairs: normalizedPairs.length,
  };

  return {
    summary,
    duplicates: duplicatePairs,
    pairs: duplicatePairs,
    exactDuplicates: exactPairs,
    normalizedDuplicates: normalizedPairs,
    groups,
  };
}

/**
 * Print CLI help documentation.
 */
function printHelp() {
  console.log(`
Almanac Resource Duplicate Detection Tool

Usage:
  node tools/find-duplicates.js [options] [dataset-files...]

Options:
  -o, --output <path>       Write the structured JSON report to a file
  -s, --summary             Print human-readable summary to stderr
  --strict, --fail-on-dupes Exit with code 1 if duplicates are found
  --case-insensitive        Treat URL paths as case-insensitive
  --preserve-protocol       Do not strip protocols (http://, https://)
  --preserve-www            Do not strip www prefixes
  --preserve-tracking       Do not strip tracking query parameters
  -h, --help                Show this help message

Default:
  If no dataset files are specified, backend/seed/almanac-seed.json is used.
`);
}

/**
 * CLI Entrypoint
 */
function main() {
  const args = process.argv.slice(2);
  let outputFile = null;
  let printSummary = false;
  let strict = false;
  const options = {};
  const filePaths = [];

  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === '-h' || arg === '--help') {
      printHelp();
      process.exit(0);
    } else if (arg === '-o' || arg === '--output') {
      outputFile = args[++i];
    } else if (arg === '-s' || arg === '--summary') {
      printSummary = true;
    } else if (arg === '--strict' || arg === '--fail-on-dupes') {
      strict = true;
    } else if (arg === '--case-insensitive') {
      options.lowercasePath = true;
    } else if (arg === '--preserve-protocol') {
      options.stripProtocol = false;
    } else if (arg === '--preserve-www') {
      options.stripWww = false;
    } else if (arg === '--preserve-tracking') {
      options.stripTrackingParams = false;
    } else if (!arg.startsWith('-')) {
      filePaths.push(arg);
    } else {
      console.error(`Unknown argument: ${arg}`);
      printHelp();
      process.exit(2);
    }
  }

  // Default to backend/seed/almanac-seed.json if no files given
  if (filePaths.length === 0) {
    const defaultSeed = path.join(__dirname, '..', 'backend', 'seed', 'almanac-seed.json');
    filePaths.push(defaultSeed);
  }

  let allResources = [];
  try {
    for (const fp of filePaths) {
      const items = loadDataset(fp);
      allResources = allResources.concat(items);
    }
  } catch (err) {
    console.error(`Error loading datasets: ${err.message}`);
    process.exit(1);
  }

  const report = findDuplicates(allResources, options);

  if (printSummary || outputFile) {
    console.error('--- Almanac Duplicate Detection Report ---');
    console.error(`Total resources scanned: ${report.summary.totalResources}`);
    console.error(`Unique normalized URLs:  ${report.summary.uniqueNormalizedUrls}`);
    console.error(`Duplicate groups found:  ${report.summary.duplicateGroupsCount}`);
    console.error(`Total duplicate pairs:   ${report.summary.totalDuplicatePairs} (${report.summary.exactDuplicatePairs} exact, ${report.summary.normalizedDuplicatePairs} normalized)`);
    if (report.groups.length > 0) {
      console.error('\nDuplicate Clusters:');
      for (const g of report.groups) {
        console.error(`  - [${g.count} items] ${g.normalizedUrl} (IDs: ${g.ids.join(', ')})`);
        for (const it of g.items) {
          console.error(`      #${it.id}: ${it.title} (${it.link})`);
        }
      }
    }
  }

  const jsonOutput = JSON.stringify(report, null, 2) + '\n';

  if (outputFile) {
    const outResolved = path.resolve(outputFile);
    fs.mkdirSync(path.dirname(outResolved), { recursive: true });
    fs.writeFileSync(outResolved, jsonOutput, 'utf8');
    console.error(`Report saved to ${outputFile}`);
  } else {
    process.stdout.write(jsonOutput);
  }

  if (strict && report.summary.totalDuplicatePairs > 0) {
    process.exit(1);
  }
}

if (require.main === module) {
  main();
}

module.exports = {
  DEFAULT_TRACKING_PARAMS,
  TRACKING_PREFIXES,
  isTrackingParam,
  normalizeUrl,
  loadDataset,
  findDuplicates,
};
