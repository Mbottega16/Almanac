import { render, screen, fireEvent } from "@testing-library/react";
import FilterBar from "./FilterBar";
import { EMPTY_FILTERS, type Filters } from "../api/filters";
import type { StandardCount } from "../api/client";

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

function renderFilterBar(props: {
  filters?: Partial<Filters>;
  onChange?: (next: Filters) => void;
  standards?: StandardCount[];
  savedCount?: number;
} = {}) {
  const currentFilters: Filters = { ...EMPTY_FILTERS, ...(props.filters || {}) };
  const handleChange = props.onChange || (() => {});
  return render(
    <FilterBar
      filters={currentFilters}
      onChange={handleChange}
      subjects={mockSubjects}
      tags={mockTags}
      standards={props.standards ?? mockStandards}
      savedCount={props.savedCount}
    />
  );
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

      // Grade band, format, theme, standard, and sort selects should have accessible names
      expect(screen.getByRole("combobox", { name: "Filter by grade band" })).toBeDefined();
      expect(screen.getByRole("combobox", { name: "Filter by format" })).toBeDefined();
      expect(screen.getByRole("combobox", { name: "Filter by theme" })).toBeDefined();
      expect(screen.getByRole("combobox", { name: "Filter by standard" })).toBeDefined();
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
  });
});
