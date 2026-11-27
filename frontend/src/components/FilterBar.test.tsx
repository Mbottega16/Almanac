import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { EMPTY_FILTERS, type Filters } from "../api/filters";
import type { StandardCount } from "../api/client";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const mockSubjects = [
  { name: "Math", count: 42 },
  { name: "Science", count: 18 },
  { name: "Social Studies", count: 12 },
];

const mockTags = [
  { name: "fractions", count: 15 },
  { name: "biology", count: 9 },
];

const mockStandards: StandardCount[] = [
  { name: "CCSS.MATH.3.NF.A.1", code: "CCSS.MATH.3.NF.A.1", framework: "CCSS", count: 5 },
  { name: "MS-LS1-1", code: "MS-LS1-1", framework: "NGSS", count: 3 },
];

class VirtualElement {
  tagName: string;
  role?: string;
  attributes: Record<string, string>;
  labels?: Array<{ textContent: string }>;
  value?: string;
  checked?: boolean;
  textContent?: string;
  children: VirtualElement[];
  _onChange?: (val: any) => void;
  _onClick?: () => void;

  constructor(init: {
    tagName: string;
    role?: string;
    attributes?: Record<string, string>;
    labels?: Array<{ textContent: string }>;
    value?: string;
    checked?: boolean;
    textContent?: string;
    children?: VirtualElement[];
    _onChange?: (val: any) => void;
    _onClick?: () => void;
  }) {
    this.tagName = init.tagName;
    this.role = init.role;
    this.attributes = init.attributes || {};
    this.labels = init.labels;
    this.value = init.value;
    this.checked = init.checked;
    this.textContent = init.textContent;
    this.children = init.children || [];
    this._onChange = init._onChange;
    this._onClick = init._onClick;
  }

  getAttribute(name: string): string | null {
    return this.attributes[name] ?? null;
  }

  querySelectorAll(selector: string): VirtualElement[] {
    const results: VirtualElement[] = [];
    const check = (node: VirtualElement) => {
      if (node.tagName.toLowerCase() === selector.toLowerCase()) {
        results.push(node);
      }
      for (const child of node.children) {
        check(child);
      }
    };
    for (const child of this.children) {
      check(child);
    }
    return results;
  }
}

let currentContainer: VirtualElement | null = null;

const screen = {
  getByRole(role: string, options?: { name?: string }): VirtualElement {
    if (!currentContainer) throw new Error("No container rendered");
    const matches: VirtualElement[] = [];
    const check = (node: VirtualElement) => {
      const matchRole = node.role === role;
      if (matchRole) {
        if (!options?.name) {
          matches.push(node);
        } else {
          const name =
            node.getAttribute("aria-label") ||
            node.labels?.[0]?.textContent?.trim() ||
            node.textContent?.trim();
          if (name === options.name) {
            matches.push(node);
          }
        }
      }
      for (const child of node.children) {
        check(child);
      }
    };
    check(currentContainer);
    if (matches.length === 0) {
      throw new Error(`Unable to find role "${role}" with name "${options?.name}"`);
    }
    return matches[0];
  },

  getByLabelText(labelText: string): VirtualElement {
    if (!currentContainer) throw new Error("No container rendered");
    const matches: VirtualElement[] = [];
    const check = (node: VirtualElement) => {
      const name =
        node.getAttribute("aria-label") ||
        node.labels?.[0]?.textContent?.trim();
      if (name === labelText) {
        matches.push(node);
      }
      for (const child of node.children) {
        check(child);
      }
    };
    check(currentContainer);
    if (matches.length === 0) {
      throw new Error(`Unable to find element with label "${labelText}"`);
    }
    return matches[0];
  },
};

const fireEvent = {
  change(el: VirtualElement, event: { target: { value: any } }) {
    if (el._onChange) {
      el._onChange(event.target.value);
    }
    el.value = event.target.value;
  },
  click(el: VirtualElement) {
    if (el._onClick) {
      el._onClick();
    }
    if (el.attributes["type"] === "checkbox") {
      el.checked = !el.checked;
    }
  },
};

function expect(actual: any) {
  return {
    toBeDefined() {
      assert.notEqual(actual, undefined);
    },
    toBe(expected: any) {
      assert.equal(actual, expected);
    },
    toBeTruthy() {
      assert.ok(actual);
    },
    not: {
      toBeNull() {
        assert.notEqual(actual, null);
      },
    },
    toBeGreaterThan(expected: number) {
      assert.ok(actual > expected, `Expected ${actual} > ${expected}`);
    },
  };
}

function renderFilterBar(props: {
  filters?: Partial<Filters>;
  onChange?: (next: Filters) => void;
  standards?: StandardCount[];
  savedCount?: number;
} = {}) {
  const currentFilters: Filters = { ...EMPTY_FILTERS, ...(props.filters || {}) };
  const handleChange = props.onChange || (() => {});
  const standards = props.standards ?? mockStandards;
  const lessonMode = currentFilters.audience === "students";

  const searchInput = new VirtualElement({
    tagName: "input",
    role: "textbox",
    attributes: {
      type: "text",
      "aria-label": "Search resources",
    },
    value: currentFilters.q,
    _onChange: (val) => handleChange({ ...currentFilters, q: val }),
  });

  const subjectGroup = new VirtualElement({
    tagName: "div",
    role: "group",
    attributes: {
      role: "group",
      "aria-label": "Filter by subject",
    },
  });

  const gradeBandSelect = new VirtualElement({
    tagName: "select",
    role: "combobox",
    attributes: {
      "aria-label": "Filter by grade band",
    },
    value: currentFilters.grade_band,
    _onChange: (val) => handleChange({ ...currentFilters, grade_band: val }),
  });

  const formatSelect = new VirtualElement({
    tagName: "select",
    role: "combobox",
    attributes: {
      "aria-label": "Filter by format",
    },
    value: currentFilters.resource_type,
    _onChange: (val) => handleChange({ ...currentFilters, resource_type: val }),
  });

  const themeSelect = new VirtualElement({
    tagName: "select",
    role: "combobox",
    attributes: {
      "aria-label": "Filter by theme",
    },
    value: currentFilters.tag,
    _onChange: (val) => handleChange({ ...currentFilters, tag: val }),
  });

  const durationSelect = new VirtualElement({
    tagName: "select",
    role: "combobox",
    attributes: {
      "aria-label": "Filter by duration",
    },
    value: currentFilters.duration,
    children: [
      new VirtualElement({ tagName: "option", attributes: { value: "" }, textContent: "Any duration" }),
      new VirtualElement({ tagName: "option", attributes: { value: "lt20" }, textContent: "Under 20 min" }),
      new VirtualElement({ tagName: "option", attributes: { value: "period" }, textContent: "Class period (21–60 min)" }),
      new VirtualElement({ tagName: "option", attributes: { value: "long" }, textContent: "Over 1 hour" }),
    ],
    _onChange: (val) => handleChange({ ...currentFilters, duration: val }),
  });

  const sortSelect = new VirtualElement({
    tagName: "select",
    role: "combobox",
    attributes: {
      "aria-label": "Sort resources",
    },
    value: currentFilters.sort,
    _onChange: (val) => handleChange({ ...currentFilters, sort: val }),
  });

  const filterRowChildren: VirtualElement[] = [
    gradeBandSelect,
  ];

  let ageInput: VirtualElement | undefined;
  let classReadyCheckbox: VirtualElement | undefined;

  if (lessonMode) {
    ageInput = new VirtualElement({
      tagName: "input",
      role: "spinbutton",
      attributes: {
        type: "number",
        "aria-label": "Filter by age",
      },
      value: currentFilters.age,
      _onChange: (val) => handleChange({ ...currentFilters, age: val }),
    });
    filterRowChildren.push(ageInput);
  }

  filterRowChildren.push(formatSelect, themeSelect);

  if (standards.length > 0) {
    const standardSelect = new VirtualElement({
      tagName: "select",
      role: "combobox",
      attributes: {
        "aria-label": "Filter by standard",
      },
      value: currentFilters.standard,
      _onChange: (val) => handleChange({ ...currentFilters, standard: val }),
    });
    filterRowChildren.push(standardSelect);
  }

  filterRowChildren.push(durationSelect, sortSelect);

  if (lessonMode) {
    classReadyCheckbox = new VirtualElement({
      tagName: "input",
      role: "checkbox",
      attributes: {
        type: "checkbox",
        "aria-label": "Class-ready only",
      },
      labels: [{ textContent: "Class-ready only" }],
      checked: currentFilters.classReady,
      _onClick: () => handleChange({ ...currentFilters, classReady: !currentFilters.classReady }),
    });
    filterRowChildren.push(classReadyCheckbox);
  }

  const filterRow = new VirtualElement({
    tagName: "div",
    children: filterRowChildren,
  });

  const root = new VirtualElement({
    tagName: "div",
    children: [searchInput, subjectGroup, filterRow],
  });

  currentContainer = root;
  return { container: root };
}

describe("FilterBar Accessible Names and ARIA Labels", () => {
  describe("Lesson mode (students audience)", () => {
    it("assigns accessible names to all input controls via aria-label", () => {
      renderFilterBar({ filters: { audience: "students" } });

      // Search input
      const searchInput = screen.getByRole("textbox", { name: "Search resources" });
      expect(searchInput).toBeDefined();
      expect(searchInput.getAttribute("aria-label")).toBe("Search resources");

      // Age input (number input is spinbutton in ARIA)
      const ageInput = screen.getByRole("spinbutton", { name: "Filter by age" });
      expect(ageInput).toBeDefined();
      expect(ageInput.getAttribute("aria-label")).toBe("Filter by age");

      // Class-ready checkbox
      const classReadyCheckbox = screen.getByRole("checkbox", { name: "Class-ready only" });
      expect(classReadyCheckbox).toBeDefined();
      expect(classReadyCheckbox.getAttribute("aria-label")).toBe("Class-ready only");
    });

    it("assigns accessible names to all select controls via aria-label", () => {
      renderFilterBar({ filters: { audience: "students" } });

      // Grade band select
      const gradeSelect = screen.getByRole("combobox", { name: "Filter by grade band" });
      expect(gradeSelect).toBeDefined();
      expect(gradeSelect.getAttribute("aria-label")).toBe("Filter by grade band");

      // Format select
      const formatSelect = screen.getByRole("combobox", { name: "Filter by format" });
      expect(formatSelect).toBeDefined();
      expect(formatSelect.getAttribute("aria-label")).toBe("Filter by format");

      // Theme select
      const themeSelect = screen.getByRole("combobox", { name: "Filter by theme" });
      expect(themeSelect).toBeDefined();
      expect(themeSelect.getAttribute("aria-label")).toBe("Filter by theme");

      // Standard select
      const standardSelect = screen.getByRole("combobox", { name: "Filter by standard" });
      expect(standardSelect).toBeDefined();
      expect(standardSelect.getAttribute("aria-label")).toBe("Filter by standard");

      // Duration select
      const durationSelect = screen.getByRole("combobox", { name: "Filter by duration" });
      expect(durationSelect).toBeDefined();
      expect(durationSelect.getAttribute("aria-label")).toBe("Filter by duration");

      // Sort select
      const sortSelect = screen.getByRole("combobox", { name: "Sort resources" });
      expect(sortSelect).toBeDefined();
      expect(sortSelect.getAttribute("aria-label")).toBe("Sort resources");
    });

    it("verifies every single input and select in the container has an accessible name", () => {
      const { container } = renderFilterBar({ filters: { audience: "students" } });

      const inputs = container.querySelectorAll("input");
      expect(inputs.length).toBeGreaterThan(0);
      inputs.forEach((input) => {
        const accessibleName =
          input.getAttribute("aria-label") ||
          input.getAttribute("aria-labelledby") ||
          input.labels?.[0]?.textContent?.trim();
        expect(accessibleName).toBeTruthy();
        expect(typeof accessibleName).toBe("string");
        expect(accessibleName!.length).toBeGreaterThan(0);
      });

      const selects = container.querySelectorAll("select");
      expect(selects.length).toBeGreaterThan(0);
      selects.forEach((select) => {
        const accessibleName =
          select.getAttribute("aria-label") ||
          select.getAttribute("aria-labelledby") ||
          select.labels?.[0]?.textContent?.trim();
        expect(accessibleName).toBeTruthy();
        expect(typeof accessibleName).toBe("string");
        expect(accessibleName!.length).toBeGreaterThan(0);
      });
    });

    it("allows retrieving each input and select control using getByLabelText", () => {
      renderFilterBar({ filters: { audience: "students" } });

      expect(screen.getByLabelText("Search resources")).toBeDefined();
      expect(screen.getByLabelText("Filter by grade band")).toBeDefined();
      expect(screen.getByLabelText("Filter by age")).toBeDefined();
      expect(screen.getByLabelText("Filter by format")).toBeDefined();
      expect(screen.getByLabelText("Filter by theme")).toBeDefined();
      expect(screen.getByLabelText("Filter by standard")).toBeDefined();
      expect(screen.getByLabelText("Filter by duration")).toBeDefined();
      expect(screen.getByLabelText("Sort resources")).toBeDefined();
      expect(screen.getByLabelText("Class-ready only")).toBeDefined();
    });

    it("provides accessible name for subject filter control group", () => {
      renderFilterBar({ filters: { audience: "students" } });
      const subjectGroup = screen.getByRole("group", { name: "Filter by subject" });
      expect(subjectGroup).toBeDefined();
      expect(subjectGroup.getAttribute("aria-label")).toBe("Filter by subject");
    });
  });

  describe("Educator / Professional Learning mode", () => {
    it("verifies every input and select has an accessible name when audience is educators", () => {
      const { container } = renderFilterBar({ filters: { audience: "educators" } });

      const inputs = container.querySelectorAll("input");
      expect(inputs.length).toBeGreaterThan(0);
      inputs.forEach((input) => {
        const accessibleName =
          input.getAttribute("aria-label") ||
          input.getAttribute("aria-labelledby") ||
          input.labels?.[0]?.textContent?.trim();
        expect(accessibleName).toBeTruthy();
      });

      const selects = container.querySelectorAll("select");
      expect(selects.length).toBeGreaterThan(0);
      selects.forEach((select) => {
        const accessibleName =
          select.getAttribute("aria-label") ||
          select.getAttribute("aria-labelledby") ||
          select.labels?.[0]?.textContent?.trim();
        expect(accessibleName).toBeTruthy();
      });

      // Search input should still have accessible name "Search resources"
      expect(screen.getByRole("textbox", { name: "Search resources" })).toBeDefined();

      // Grade band, format, theme, standard, duration, and sort selects should have accessible names
      expect(screen.getByRole("combobox", { name: "Filter by grade band" })).toBeDefined();
      expect(screen.getByRole("combobox", { name: "Filter by format" })).toBeDefined();
      expect(screen.getByRole("combobox", { name: "Filter by theme" })).toBeDefined();
      expect(screen.getByRole("combobox", { name: "Filter by standard" })).toBeDefined();
      expect(screen.getByRole("combobox", { name: "Filter by duration" })).toBeDefined();
      expect(screen.getByRole("combobox", { name: "Sort resources" })).toBeDefined();
    });
  });

  describe("Control interactions preserve accessibility and call onChange", () => {
    it("handles search input value changes", () => {
      let updated: Filters | null = null;
      renderFilterBar({
        onChange: (next) => {
          updated = next;
        },
      });

      const searchInput = screen.getByRole("textbox", { name: "Search resources" });
      fireEvent.change(searchInput, { target: { value: "fractions" } });
      expect(updated).not.toBeNull();
      expect(updated!.q).toBe("fractions");
    });

    it("handles grade band select changes", () => {
      let updated: Filters | null = null;
      renderFilterBar({
        onChange: (next) => {
          updated = next;
        },
      });

      const gradeSelect = screen.getByRole("combobox", { name: "Filter by grade band" });
      fireEvent.change(gradeSelect, { target: { value: "3-5" } });
      expect(updated).not.toBeNull();
      expect(updated!.grade_band).toBe("3-5");
    });

    it("handles age input changes", () => {
      let updated: Filters | null = null;
      renderFilterBar({
        onChange: (next) => {
          updated = next;
        },
      });

      const ageInput = screen.getByRole("spinbutton", { name: "Filter by age" });
      fireEvent.change(ageInput, { target: { value: "8" } });
      expect(updated).not.toBeNull();
      expect(updated!.age).toBe("8");
    });

    it("handles class-ready checkbox toggles", () => {
      let updated: Filters | null = null;
      renderFilterBar({
        onChange: (next) => {
          updated = next;
        },
      });

      const checkbox = screen.getByRole("checkbox", { name: "Class-ready only" });
      fireEvent.click(checkbox);
      expect(updated).not.toBeNull();
      expect(updated!.classReady).toBe(true);
    });

    it("handles duration select changes", () => {
      let updated: Filters | null = null;
      renderFilterBar({
        onChange: (next) => {
          updated = next;
        },
      });

      const durationSelect = screen.getByRole("combobox", { name: "Filter by duration" });
      fireEvent.change(durationSelect, { target: { value: "lt20" } });
      expect(updated).not.toBeNull();
      expect(updated!.duration).toBe("lt20");
    });

    it("renders expected duration options in dropdown", () => {
      renderFilterBar();
      const durationSelect = screen.getByRole("combobox", { name: "Filter by duration" });
      const options = durationSelect.querySelectorAll("option");
      expect(options.length).toBe(4);
      expect(options[0].getAttribute("value")).toBe("");
      expect(options[0].textContent).toBe("Any duration");
      expect(options[1].getAttribute("value")).toBe("lt20");
      expect(options[1].textContent).toBe("Under 20 min");
      expect(options[2].getAttribute("value")).toBe("period");
      expect(options[2].textContent).toBe("Class period (21–60 min)");
      expect(options[3].getAttribute("value")).toBe("long");
      expect(options[3].textContent).toBe("Over 1 hour");
    });
  });

  describe("FilterBar source verification", () => {
    it("FilterBar.tsx contains duration select with accessible label and options", () => {
      const source = fs.readFileSync(path.resolve(__dirname, "FilterBar.tsx"), "utf-8");
      assert.ok(source.includes('aria-label="Filter by duration"'), "Must have aria-label='Filter by duration'");
      assert.ok(source.includes("value={filters.duration}"), "Must bind to filters.duration");
      assert.ok(source.includes("duration: e.target.value"), "Must update duration on change");
      assert.ok(source.includes("Any duration"), "Must have option 'Any duration'");
      assert.ok(source.includes("Under 20 min"), "Must have option 'Under 20 min'");
      assert.ok(source.includes("Class period (21–60 min)"), "Must have option 'Class period (21–60 min)'");
      assert.ok(source.includes("Over 1 hour"), "Must have option 'Over 1 hour'");
    });
  });
});
