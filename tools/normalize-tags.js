#!/usr/bin/env node

/**
 * tools/normalize-tags.js
 *
 * Standalone offline resource tag normalization script for Almanac JSON resource fixtures.
 * Transforms all tag strings to lowercase kebab-case (e.g., 'K-12 Math' -> 'k-12-math',
 * 'Science Experiments' -> 'science-experiments'), deduplicates tags per entry, and sorts
 * tags alphabetically.
 *
 * Usage:
 *   node tools/normalize-tags.js [options] [dataset-files...]
 *
 * Options:
 *   --dir, -d <path>   Directory containing JSON fixtures to scan (defaults to backend/data)
 *   --check            Check only; do not write files. Exit code 1 if unnormalized tags found
 *   --quiet, -q        Suppress detailed progress output
 *   --help, -h         Show help message
 */

const fs = require('fs');
const path = require('path');

/**
 * Normalize a single tag string to lowercase kebab-case.
 *
 * @param {string} tag
 * @returns {string}
 */
function toKebabCase(tag) {
  if (typeof tag !== 'string') return '';
  let s = tag.trim();
  if (!s) return '';

  // Split lowercase to uppercase transitions: e.g. "ScienceExperiments" -> "Science-Experiments"
  s = s.replace(/([a-z])([A-Z])/g, '$1-$2');
  // Split consecutive uppercase followed by uppercase+lowercase: e.g. "HTMLParser" -> "HTML-Parser"
  s = s.replace(/([A-Z]+)([A-Z][a-z])/g, '$1-$2');
  // Replace non-alphanumeric sequences with a hyphen
  s = s.replace(/[^a-zA-Z0-9]+/g, '-');
  // Trim hyphens and lowercase
  return s.replace(/^-+|-+$/g, '').toLowerCase();
}

/**
 * Normalize, deduplicate, and sort an array of tags.
 *
 * @param {string[]} tags
 * @returns {string[]}
 */
function normalizeTags(tags) {
  if (!Array.isArray(tags)) return [];
  const seen = new Set();
  const result = [];

  for (const t of tags) {
    if (typeof t !== 'string') continue;
    const norm = toKebabCase(t);
    if (norm && !seen.has(norm)) {
      seen.add(norm);
      result.push(norm);
    }
  }

  return result.sort();
}

/**
 * Normalize tags in a single resource entry object.
 *
 * @param {object} entry
 * @returns {{entry: object, changed: boolean}}
 */
function normalizeResourceEntry(entry) {
  if (!entry || typeof entry !== 'object' || Array.isArray(entry)) {
    return { entry, changed: false };
  }

  if (Array.isArray(entry.tags)) {
    const origTags = entry.tags;
    const newTags = normalizeTags(origTags);
    const changed = JSON.stringify(origTags) !== JSON.stringify(newTags);
    if (changed) {
      entry.tags = newTags;
    }
    return { entry, changed };
  }

  return { entry, changed: false };
}

/**
 * Normalize tags across fixture data structures.
 *
 * @param {any} data
 * @returns {{data: any, changed: boolean, modifiedCount: number}}
 */
function normalizeFixtureData(data) {
  let changed = false;
  let modifiedCount = 0;

  if (Array.isArray(data)) {
    for (const item of data) {
      if (item && typeof item === 'object') {
        const res = normalizeResourceEntry(item);
        if (res.changed) {
          changed = true;
          modifiedCount++;
        }
      }
    }
  } else if (data && typeof data === 'object') {
    if (Array.isArray(data.resources)) {
      for (const item of data.resources) {
        if (item && typeof item === 'object') {
          const res = normalizeResourceEntry(item);
          if (res.changed) {
            changed = true;
            modifiedCount++;
          }
        }
      }
    } else if (Array.isArray(data.tags)) {
      const res = normalizeResourceEntry(data);
      if (res.changed) {
        changed = true;
        modifiedCount++;
      }
    }
  }

  return { data, changed, modifiedCount };
}

/**
 * Normalize a single JSON fixture file.
 *
 * @param {string} filePath
 * @param {boolean} inPlace
 * @returns {{changed: boolean, totalEntries: number, modifiedEntries: number}}
 */
function normalizeFixtureFile(filePath, inPlace = true) {
  const resolved = path.resolve(filePath);
  if (!fs.existsSync(resolved) || !fs.statSync(resolved).isFile()) {
    throw new Error(`Fixture file not found: ${resolved}`);
  }

  const rawText = fs.readFileSync(resolved, 'utf-8');
  const data = JSON.parse(rawText);

  let totalEntries = 0;
  if (Array.isArray(data)) {
    totalEntries = data.length;
  } else if (data && typeof data === 'object') {
    if (Array.isArray(data.resources)) {
      totalEntries = data.resources.length;
    } else if (data.tags) {
      totalEntries = 1;
    }
  }

  const result = normalizeFixtureData(data);

  if (result.changed && inPlace) {
    const formatted = JSON.stringify(result.data, null, 2) + '\n';
    fs.writeFileSync(resolved, formatted, 'utf-8');
  }

  return {
    changed: result.changed,
    totalEntries,
    modifiedEntries: result.modifiedCount,
  };
}

/**
 * Scan directory and normalize all JSON files.
 *
 * @param {string} targetDir
 * @param {boolean} inPlace
 */
function scanAndNormalizeFixtures(targetDir, inPlace = true) {
  const resolvedDir = path.resolve(targetDir);
  if (!fs.existsSync(resolvedDir) || !fs.statSync(resolvedDir).isDirectory()) {
    return {
      targetDir: resolvedDir,
      filesScanned: 0,
      filesModified: 0,
      entriesScanned: 0,
      entriesModified: 0,
      results: [],
    };
  }

  const entries = fs.readdirSync(resolvedDir);
  const jsonFiles = entries
    .filter((f) => f.endsWith('.json'))
    .sort()
    .map((f) => path.join(resolvedDir, f));

  const fixturesSubdir = path.join(resolvedDir, 'fixtures');
  if (fs.existsSync(fixturesSubdir) && fs.statSync(fixturesSubdir).isDirectory()) {
    const subEntries = fs.readdirSync(fixturesSubdir);
    for (const f of subEntries.sort()) {
      if (f.endsWith('.json')) {
        const fullPath = path.join(fixturesSubdir, f);
        if (!jsonFiles.includes(fullPath)) {
          jsonFiles.push(fullPath);
        }
      }
    }
  }

  const summary = {
    targetDir: resolvedDir,
    filesScanned: jsonFiles.length,
    filesModified: 0,
    entriesScanned: 0,
    entriesModified: 0,
    results: [],
  };

  for (const jf of jsonFiles) {
    const fileRes = normalizeFixtureFile(jf, inPlace);
    if (fileRes.changed) {
      summary.filesModified++;
    }
    summary.entriesScanned += fileRes.totalEntries;
    summary.entriesModified += fileRes.modifiedEntries;
    summary.results.push({
      file: jf,
      changed: fileRes.changed,
      totalEntries: fileRes.totalEntries,
      modifiedEntries: fileRes.modifiedEntries,
    });
  }

  return summary;
}

function printUsage() {
  console.log(`
Usage:
  node tools/normalize-tags.js [options] [dataset-files...]

Options:
  --dir, -d <path>   Directory containing JSON fixtures (default: backend/data)
  --check            Check only; exit 1 if unnormalized tags found
  --quiet, -q        Suppress detailed progress output
  --help, -h         Show this help message
`);
}

function main() {
  const args = process.argv.slice(2);
  let check = false;
  let quiet = false;
  let customDir = null;
  const files = [];

  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === '--help' || arg === '-h') {
      printUsage();
      process.exit(0);
    } else if (arg === '--check') {
      check = true;
    } else if (arg === '--quiet' || arg === '-q') {
      quiet = true;
    } else if (arg === '--dir' || arg === '-d') {
      customDir = args[++i];
    } else if (!arg.startsWith('-')) {
      files.push(arg);
    }
  }

  const inPlace = !check;

  if (files.length > 0) {
    let anyChanged = false;
    for (const f of files) {
      try {
        const res = normalizeFixtureFile(f, inPlace);
        if (res.changed) anyChanged = true;
        if (!quiet) {
          const status = inPlace && res.changed ? 'MODIFIED' : res.changed ? 'NEEDS_NORMALIZATION' : 'CLEAN';
          console.log(`[${status}] ${path.basename(f)}: ${res.modifiedEntries}/${res.totalEntries} entries modified`);
        }
      } catch (err) {
        console.error(`Error processing '${f}': ${err.message}`);
        process.exit(2);
      }
    }
    if (check && anyChanged) process.exit(1);
    process.exit(0);
  }

  const defaultDir = customDir || path.resolve(__dirname, '../backend/data');
  const summary = scanAndNormalizeFixtures(defaultDir, inPlace);

  if (!quiet) {
    console.log(`Scanned ${summary.filesScanned} JSON file(s) in ${summary.targetDir}`);
    console.log(`Files modified: ${summary.filesModified}, Entries modified: ${summary.entriesModified}/${summary.entriesScanned}`);
    for (const r of summary.results) {
      const status = inPlace && r.changed ? 'MODIFIED' : r.changed ? 'NEEDS_NORMALIZATION' : 'CLEAN';
      console.log(`  [${status}] ${path.basename(r.file)} (${r.modifiedEntries}/${r.totalEntries} entries)`);
    }
  }

  if (check && summary.filesModified > 0) {
    process.exit(1);
  }
}

if (require.main === module) {
  main();
}

module.exports = {
  toKebabCase,
  normalizeTags,
  normalizeResourceEntry,
  normalizeFixtureData,
  normalizeFixtureFile,
  scanAndNormalizeFixtures,
};
